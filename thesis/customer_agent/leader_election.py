"""K8s Lease-based leader election for customer-agent periodic IOTA polling.

Design goals:
- Exactly one Pod (leader) runs the background IOTA query/notify pipeline;
  all other Pods still serve API traffic (Gunicorn / mTLS).
- Fallback for Docker/dev single-instance: no Lease needed; treat self as leader.
- No exactly-once guarantee: we don't claim Telegram sends happen once.
  Leader election only reduces concurrent pollers; residual duplicate-send
  risk remains when two Pods race across a leader hand-off.

Environment overrides:
  LEADER_ELECTION_ENABLED (default "1")
      Set to "0" in Docker single-instance dev to skip all K8s calls.
  POD_NAME / POD_NAMESPACE (injected by K8s downward API)
      Used as the Lease holder identity. If either is missing, fall back to
      hostname + thesis namespace.
  K8S_LEADER_LEASE_NAME / K8S_LEADER_LEASE_NAMESPACE
      Lease object coordinates.
  K8S_LEASE_RENEW_SECONDS (default 10), K8S_LEASE_RETRY_AFTER_SECONDS (default 5)
      Renewal heartbeat + re-attempt interval.

The module exposes a small state machine:

    class K8sLeaderElector:
        def start()          # acquires the Lease, starts the renewal thread
        def stop()          # releases the Lease (sets holder to None)
        def is_leader() -> bool
        def run_polling_forever()  # block until this Pod stops being leader
"""

import os
import socket
import time
import threading
import logging
import datetime

# K8s client is optional: when missing (offline dev / Docker), we fall back to
# "single-instance" mode in which every Pod assumes the leader role.
try:
    from kubernetes import client, config, watch  # noqa: F401
    from kubernetes.client.exceptions import ApiException
    K8S_AVAILABLE = True
except Exception:  # pragma: no cover - kubernetes not installed
    K8S_AVAILABLE = False
    client = None
    config = None
    watch = None
    ApiException = Exception

LOG = logging.getLogger("customer_agent.leader")


def _utc_now():
    """Current time as a timezone-aware UTC datetime.

    Kubernetes' V1LeaseSpec.renew_time / acquire_time are `datetime` fields
    (openapi_types == 'datetime'); they must be written as timezone-aware UTC
    datetimes so the wire format serializes to RFC3339 correctly.
    """
    return datetime.datetime.now(datetime.timezone.utc)


def _lease_renew_age_seconds(renew_time, skew_tolerance_seconds=None):
    """Return the *skew-corrected* age in seconds of a Lease renew_time.

    Returns one of:
      - a non-negative float: the corrected age (lower-bounded at 0).
      - None: the value is unparseable OR is a suspiciously-future timestamp
        beyond the clock-skew tolerance. Callers treat None as "cannot be
        safely judged fresh" and therefore fail closed (stale).

    Clock-skew semantics:
      - K8s API server reports RFC3339 UTC; Pods on different nodes may have
        NTP skew. A small negative raw age (renew_time slightly in the future)
        is expected and is clamped to 0 (the Lease is at most "just renewed").
      - A renew_time that lies FURTHER in the future than ``skew_tolerance_seconds``
        is anomalous (bad clock / tampering). We refuse to call it fresh:
        returning None lets a peer take over, which is the conservative,
        fail-closed choice. We never let a suspicious future timestamp extend
        another Pod's hold.
      - This does NOT lengthen the Lease validity window: the caller still
        uses ``stale = age is None or age > renew_seconds`` with the corrected,
        lower-bounded age. A clamped-to-0 future timestamp simply means "treat
        as just renewed", not "renewed renew_seconds+tolerance ago".

    Accepts:
      - a timezone-aware datetime (UTC) -> normal case
      - a naive datetime -> explicitly assumed to be UTC; attached so the
        comparison against aware 'now' is well-defined (no TypeError).
      - None / non-datetime -> None (fail closed).

    ``skew_tolerance_seconds`` defaults to the module-level
    ``CLOCK_SKEW_TOLERANCE_SECONDS`` when not supplied.
    """
    if renew_time is None:
        return None
    if not isinstance(renew_time, datetime.datetime):
        # Unexpected wire type (e.g. an int or a raw method): cannot parse
        # safely -> fail closed.
        return None
    if renew_time.tzinfo is None:
        renew_time = renew_time.replace(tzinfo=datetime.timezone.utc)
    raw_age = (_utc_now() - renew_time).total_seconds()
    if raw_age < 0:
        # renew_time is in the future. Small negative ages (within the clock
        # skew tolerance) are treated as "just renewed" (age 0). A future
        # timestamp that exceeds the tolerance is anomalous -> fail closed.
        tolerance = (CLOCK_SKEW_TOLERANCE_SECONDS if skew_tolerance_seconds is None
                     else skew_tolerance_seconds)
        if -raw_age <= tolerance:
            return 0.0
        return None
    return raw_age


# ---------------------------------------------------------------------------
# Module-level env knobs
# ---------------------------------------------------------------------------
LEASE_ENABLED = os.getenv("LEADER_ELECTION_ENABLED", "1") not in ("0", "false", "False")
LEASE_NAME = os.getenv("K8S_LEADER_LEASE_NAME", "customer-agent-poll-leader")
LEASE_NAMESPACE = os.getenv("K8S_LEADER_LEASE_NAMESPACE", os.getenv("POD_NAMESPACE", "thesis"))
RENEW_SECONDS = int(os.getenv("K8S_LEASE_RENEW_SECONDS", "10"))
RETRY_SECONDS = int(os.getenv("K8S_LEASE_RETRY_AFTER_SECONDS", "5"))
# Clock-skew tolerance for Lease renew_time. A renew_time that is in the
# future by at most this many seconds is treated as "just renewed" (age 0).
# Beyond this, the timestamp is anomalous and the Lease is treated as stale
# (fail closed) so a mis-clocked Pod cannot extend another Pod's hold.
# Defaults to the retry interval (5s): small enough not to mask genuine
# staleness, large enough to absorb normal NTP jitter across cluster nodes.
CLOCK_SKEW_TOLERANCE_SECONDS = int(os.getenv("K8S_CLOCK_SKEW_TOLERANCE_SECONDS", "5"))


def _holder_id():
    """Identity of this Pod.

    POD_NAME / POD_NAMESPACE are injected by the K8s downward API. When run
    outside K8s (Docker / host dev), fall back to hostname so Lease logic
    still works against a real cluster if one is reachable.
    """
    pod_name = os.getenv("POD_NAME")
    if not pod_name:
        pod_name = socket.gethostname()
    ns = os.getenv("POD_NAMESPACE", "default")
    return f"{ns}/{pod_name}"


def _connect_k8s():
    """Build a K8s ApiClient. Returns None if K8s is unavailable.

    Strategy:
      1. Try in-cluster config (service-account token / CA mounted by K8s).
      2. On failure, try host kubeconfig (developer workstation / CI).
      3. If both fail, return None — caller falls back to single-instance mode.
    """
    if not K8S_AVAILABLE:
        LOG.warning("kubernetes python client not installed; falling back to single-instance mode")
        return None
    in_cluster_error = None
    try:
        config.load_incluster_config()
    except Exception as e:  # noqa: BLE001
        in_cluster_error = e
        LOG.debug("in-cluster config failed: %s", e)
    if in_cluster_error is None:
        return client.ApiClient()
    # In-cluster not available (e.g. running outside a Pod) — try host kubeconfig.
    try:
        config.load_kube_config()
    except Exception as e:  # noqa: BLE001
        LOG.warning(
            "k8s client not available: in-cluster failed (%s), host kubeconfig failed (%s); "
            "falling back to single-instance mode",
            in_cluster_error, e,
        )
        return None
    return client.ApiClient()


class K8sLeaderElector:
    """Lease-based leader election.

    Only one instance should be constructed per process. Call start() once
    and, for each background loop iteration, call is_leader() to decide
    whether to run work.
    """

    def __init__(self,
                 lease_name: str = LEASE_NAME,
                 namespace: str = LEASE_NAMESPACE,
                 renew_seconds: int = RENEW_SECONDS,
                 retry_seconds: int = RETRY_SECONDS,
                 api_client=None,
                 enabled: bool = LEASE_ENABLED):
        self.lease_name = lease_name
        self.namespace = namespace
        self.renew_seconds = renew_seconds
        self.retry_seconds = retry_seconds
        self.api_client = api_client
        self.enabled = enabled
        self.holder = _holder_id()
        self._is_leader = False
        self._renew_thread = None
        self._stop = threading.Event()
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def start(self):
        """Attempt to acquire the Lease and start the renewal thread."""
        if not self.enabled:
            LOG.info("Leader election disabled; assuming leader role (single-instance mode)")
            self._is_leader = True
            return
        if self._renew_thread is not None:
            return
        if self.api_client is None:
            self.api_client = _connect_k8s()
            if self.api_client is None:
                LOG.warning("Falling back to single-instance leader mode (no K8s client)")
                self._is_leader = True
                return
        self._acquire_or_renew()
        self._stop.clear()
        self._renew_thread = threading.Thread(
            target=self._renew_loop, daemon=True, name="lease-renewal"
        )
        self._renew_thread.start()

    def stop(self):
        """Release the Lease and stop the renewal thread."""
        if self._renew_thread is not None:
            self._stop.set()
            try:
                self._renew_thread.join(timeout=self.retry_seconds + 1)
            except Exception:  # noqa: BLE001
                pass
            self._renew_thread = None
        if self.enabled and self.api_client is not None:
            self._release()
        self._is_leader = False

    def is_leader(self) -> bool:
        return self._is_leader

    def run_polling_forever(self, work_fn, interval_seconds: int = 3):
        """Block until stop() is called, calling work_fn only while this Pod
        holds a confirmed Lease.

        When this Pod is not the leader (e.g. Lease API failure, or another
        Pod owns the fresh Lease), the loop idles but keeps re-checking; it
        does NOT exit. Polling resumes automatically once this Pod re-acquires
        confirmed leadership (via the renew loop). Gunicorn / mTLS API servers
        run in separate threads and are unaffected.
        """
        while not self._stop.is_set():
            if self.is_leader():
                try:
                    work_fn()
                except Exception as e:  # noqa: BLE001
                    LOG.exception("polling work_fn failed: %s", e)
            # Sleep in small slices so a stop() call wakes us promptly
            for _ in range(int(interval_seconds * 10)):
                if self._stop.is_set():
                    break
                time.sleep(0.1)

    # ------------------------------------------------------------------
    # Internal Lease management
    # ------------------------------------------------------------------
    def _acquire_or_renew(self):
        """Create / renew the Lease. Sets self._is_leader accordingly.

        In K8s mode (api_client present), leadership is granted ONLY after a
        successful write AND a confirming re-read shows holder_identity is
        this Pod. Any API interaction failure (read/create/replace) DEMOTES
        this Pod to non-leader — it never self-promotes on uncertainty, so
        two Pods can't both assume leadership during an API-server outage.
        """
        if self.api_client is None:
            # No K8s client at all (Docker / single-instance dev): treat self
            # as leader without any Lease interaction.
            self._is_leader = True
            return
        try:
            v1 = client.CoordinationV1Api(self.api_client)
            now = _utc_now()
            lease_holder = self.holder
            try:
                existing = v1.read_namespaced_lease(self.lease_name, self.namespace)
            except ApiException as e:
                if e.status == 404:
                    existing = None
                else:
                    raise
            if existing is None:
                body = client.V1Lease(
                    metadata=client.V1ObjectMeta(name=self.lease_name),
                    spec=client.V1LeaseSpec(
                        holder_identity=lease_holder,
                        acquire_time=now,
                        renew_time=now,
                        lease_duration_seconds=self.renew_seconds,
                    ),
                )
                v1.create_namespaced_lease(self.namespace, body)
                confirmed = self._confirm_leadership(v1, lease_holder)
                self._is_leader = confirmed
                if confirmed:
                    LOG.info("Lease created; holder=%s", lease_holder)
                else:
                    LOG.warning(
                        "Lease created but ownership confirmation failed; holder=%s",
                        lease_holder,
                    )
                return
            spec = existing.spec or client.V1LeaseSpec()
            holder = spec.holder_identity
            renew_ts = spec.renew_time
            # A Lease is stale when it has no renewal recorded, or when the
            # last renewal is older than renew_seconds. _lease_renew_age_seconds
            # returns a skew-corrected, lower-bounded age: small future
            # timestamps within the clock-skew tolerance clamp to 0 (fresh),
            # while anomalous future timestamps beyond the tolerance return
            # None (treated as stale). Parse failures likewise fail closed
            # (stale) — never a reason to assume we may poll.
            age = _lease_renew_age_seconds(renew_ts)
            stale = age is None or age > self.renew_seconds
            if holder == lease_holder or stale:
                spec.holder_identity = lease_holder
                spec.renew_time = _utc_now()
                spec.lease_duration_seconds = self.renew_seconds
                existing.spec = spec
                v1.replace_namespaced_lease(self.lease_name, self.namespace, existing)
                confirmed = self._confirm_leadership(v1, lease_holder)
                self._is_leader = confirmed
                if confirmed:
                    LOG.info("Lease acquired/refreshed; holder=%s", lease_holder)
                else:
                    LOG.warning(
                        "Lease replace succeeded but ownership confirmation failed; "
                        "holder=%s",
                        lease_holder,
                    )
            else:
                self._is_leader = False
                LOG.debug("Lease held by %s; not stale; skipping", holder)
        except Exception as e:  # noqa: BLE001
            # In K8s mode, uncertainty (any Lease interaction failure) always
            # means "stop polling" — never self-promote on a broken API call.
            LOG.warning("Lease interaction failed; demoting to non-leader: %s", e)
            self._is_leader = False

    def _confirm_leadership(self, v1, expected_holder):
        """Re-read the Lease and verify holder_identity actually matches.

        Guards against a race where another Pod replaced the Lease between
        our write and our ``_is_leader`` assignment.
        """
        try:
            current = v1.read_namespaced_lease(self.lease_name, self.namespace)
            spec = current.spec or client.V1LeaseSpec()
            return spec.holder_identity == expected_holder
        except Exception:  # noqa: BLE001
            return False

    def _renew_loop(self):
        """Background renewal: every renew_seconds, re-acquire the Lease.

        If the renewal fails or another Pod has taken the Lease, demote
        this Pod to a non-leader. This implements the fail-over: when
        the previous holder Pod dies, its Lease stops being renewed, and
        the next heartbeat from a peer will succeed.
        """
        while not self._stop.is_set():
            try:
                self._acquire_or_renew()
            except Exception as e:  # noqa: BLE001
                LOG.warning("renewal loop error: %s", e)
                self._is_leader = False
            time.sleep(self.retry_seconds)

    def _release(self):
        """Best-effort Lease release on shutdown.

        Only this Pod clears the holder, and only while it still holds the
        Lease. This prevents a shutting-down Pod from wiping a Lease that a
        peer has already taken over (which would open a leader-less window).
        Any API error fails closed: we simply log and leave the Lease alone.
        """
        if self.api_client is None:
            return
        try:
            v1 = client.CoordinationV1Api(self.api_client)
            try:
                existing = v1.read_namespaced_lease(self.lease_name, self.namespace)
            except ApiException as e:
                if e.status == 404:
                    LOG.info("Lease not found on release; nothing to release")
                    return
                raise
            spec = existing.spec
            # Guard: only clear a Lease that this Pod still holds. If a peer
            # has already taken it over (holder != self), or holder is None
            # (already released), do NOT modify the peer's Lease.
            if spec is None or spec.holder_identity != self.holder:
                LOG.info(
                    "Lease no longer held by %s (current holder=%s); skipping release",
                    self.holder,
                    spec.holder_identity if spec is not None else None,
                )
                return
            spec.holder_identity = None
            spec.renew_time = _utc_now()
            try:
                v1.replace_namespaced_lease(self.lease_name, self.namespace, existing)
                LOG.info("Lease released")
            except ApiException as e:
                if e.status == 409:
                    # Optimistic-concurrency conflict: another Pod changed the
                    # Lease between our read and replace. We must NOT blind-
                    # retry with stale data; abandon the release.
                    LOG.info(
                        "Lease release hit 409 (concurrent update); abandoning release"
                    )
                    return
                raise
        except Exception as e:  # noqa: BLE001
            LOG.debug("Lease release failed: %s", e)
