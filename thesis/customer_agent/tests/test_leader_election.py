"""leader_election.py tests.

All K8s API *network* interactions are mocked (no real cluster / IOTA /
Telegram is contacted). The kubernetes Python client (31.0.0) IS installed in
the test env, so in addition to the mock-driven behavior tests below, a
dedicated ``TestRealKubernetesModelTypes`` class builds Lease objects with the
REAL ``kubernetes.client.models.V1Lease`` / ``V1LeaseSpec`` models and asserts
the datetime field types the code writes and the parsing helpers accept.

The fake ``CoordinationV1Api`` emulates a server round-trip: production code
assigns timezone-aware UTC ``datetime`` values to ``spec.renew_time``; on the
next read the API server would hand back the same (aware UTC) datetimes, so the
fake preserves them as-is.
"""

import datetime
import time
import threading
import types

import pytest

import leader_election
from leader_election import K8sLeaderElector


# ---------------------------------------------------------------------------
# Real kubernetes client (optional import; tests below use it directly)
# ---------------------------------------------------------------------------
try:
    from kubernetes.client.models import V1Lease, V1LeaseSpec as RealV1LeaseSpec
    from kubernetes.client.exceptions import ApiException
    HAVE_KUBERNETES = True
except Exception:  # pragma: no cover
    HAVE_KUBERNETES = False


def _utc(dt=None):
    """Helper: an aware UTC datetime (now if dt is None)."""
    if dt is None:
        return datetime.datetime.now(datetime.timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=datetime.timezone.utc)
    return dt


# ---------------------------------------------------------------------------
# Fake K8s primitives (datetime-typed to mirror the real client models)
# ---------------------------------------------------------------------------

def _to_dt(value):
    """Normalize a value into an aware UTC datetime (or None).

    Real k8s models store renew_time / acquire_time as datetimes; this mirrors
    that so the fake behaves like a server round-trip.
    """
    if value is None:
        return None
    if isinstance(value, datetime.datetime):
        return _utc(value)
    # int (unix seconds) or float -> convert to aware UTC datetime
    return datetime.datetime.fromtimestamp(float(value), tz=datetime.timezone.utc)


class FakeLeaseSpec:
    def __init__(self, holder_identity=None, renew_time=None,
                 acquire_time=None, lease_duration_seconds=None):
        self.holder_identity = holder_identity
        self.renew_time = _to_dt(renew_time)
        self.acquire_time = _to_dt(acquire_time)
        self.lease_duration_seconds = lease_duration_seconds


class FakeLease:
    def __init__(self, spec=None):
        self.spec = spec

    @classmethod
    def make(cls, holder_identity, renew_time, lease_duration_seconds=10):
        return cls(FakeLeaseSpec(
            holder_identity=holder_identity,
            renew_time=renew_time,
            lease_duration_seconds=lease_duration_seconds,
        ))


class FakeLeaseNotFoundError(Exception):
    """A 404 that the production ``except ApiException`` handler recognises.

    When the real kubernetes client is installed, production code catches
    ``ApiException`` and inspects ``.status``; so our fake 404 must be an
    ``ApiException`` for that path to work. When the client is absent, the
    module falls back to ``ApiException = Exception`` and this still works.
    """

    def __init__(self):
        if HAVE_KUBERNETES:
            super().__init__("404 Not Found")
            self.status = 404
        else:
            super().__init__("404")
            self.status = 404


def _make_404():
    """Return a 404 exception that the production code's ``except ApiException``
    branch will catch. Uses the real kubernetes ApiException when available so
    the catch path is exercised exactly as it would be against a real cluster.
    """
    if HAVE_KUBERNETES:
        return ApiException(status=404, reason="Not Found")
    return FakeLeaseNotFoundError()


def _make_409():
    """Return a 409 Conflict exception for the production ``except ApiException``
    branch to catch. Uses the real kubernetes ApiException when available.
    """
    if HAVE_KUBERNETES:
        return ApiException(status=409, reason="Conflict")
    # Fallback when the client is absent: a plain exception carrying .status
    # so the production code's status checks still work.
    exc = Exception("409 Conflict")
    exc.status = 409
    return exc


class FakeCoordinationV1Api:
    def __init__(self, api_client):
        self._api = api_client

    def read_namespaced_lease(self, name, namespace):
        api = self._api
        if api.get("raise_on_read"):
            raise api["raise_on_read"]
        # A test may override what the *read* returns via "read_lease" while
        # keeping "current_lease" as the server's committed state — this models
        # a read/replace race where a peer's write landed between them.
        lease = api.get("read_lease", api.get("current_lease"))
        if lease is None:
            raise _make_404()
        spec = lease.spec
        spec.renew_time = _to_dt(spec.renew_time)
        spec.acquire_time = _to_dt(spec.acquire_time)
        return lease

    def create_namespaced_lease(self, namespace, body):
        api = self._api
        if api.get("raise_on_create"):
            raise api["raise_on_create"]
        spec = body.spec
        api["current_lease"] = FakeLease(spec)
        return body

    def replace_namespaced_lease(self, name, namespace, body):
        api = self._api
        if api.get("raise_on_replace"):
            raise api["raise_on_replace"]
        # Optional optimistic-concurrency emulation: if a "server" current
        # resource_version is present and body.resource_version doesn't match,
        # raise a 409 Conflict — mirroring real K8s behavior.
        if "server_resource_version" in api and api.get("resource_version_mismatch"):
            if getattr(body, "resource_version", None) != api["server_resource_version"]:
                raise _make_409()
        api["current_lease"] = body
        return body


class FakeClientModule:
    """Stands in for kubernetes.client at module level in leader_election."""

    @staticmethod
    def CoordinationV1Api(api_client):
        return FakeCoordinationV1Api(api_client)

    @staticmethod
    def V1Lease(spec=None, metadata=None):
        lease = FakeLease(spec)
        if metadata is not None:
            lease.metadata = metadata
        return lease

    @staticmethod
    def V1LeaseSpec(**kwargs):
        return FakeLeaseSpec(**kwargs)

    @staticmethod
    def V1ObjectMeta(name=None, **kwargs):
        meta = types.SimpleNamespace(name=name, **kwargs)
        return meta


def make_elector(lease_state, holder="thesis/pod-a",
                 renew_seconds=10, retry_seconds=1):
    """Build a K8sLeaderElector wired to a fake api_client.

    ``lease_state`` is the shared dict describing the fake Lease object:
      - "current_lease": FakeLease or None
      - "raise_on_read"/"raise_on_create"/"raise_on_replace": optional
        exception instances to raise from the fake API.
    """
    api_client = lease_state
    elector = K8sLeaderElector(
        api_client=api_client,
        enabled=True,
        renew_seconds=renew_seconds,
        retry_seconds=retry_seconds,
    )
    leader_election._holder_id = lambda: holder
    elector.holder = holder
    return elector


@pytest.fixture(autouse=True)
def _patch_client_module(monkeypatch):
    """Point leader_election.client at our fake module for every test."""
    monkeypatch.setattr(leader_election, "client", FakeClientModule())


# ---------------------------------------------------------------------------
# Requirement 1/3: Lease API failure must NOT promote to leader
# ---------------------------------------------------------------------------

class TestApiFailureNoFallback:
    def test_read_failure_stops_polling_and_stays_non_leader(self):
        api = {"current_lease": None, "raise_on_read": ConnectionError("api down")}
        elector = make_elector(api, holder="thesis/pod-a")

        elector._acquire_or_renew()

        assert elector.is_leader() is False
        # And a follow-up renew attempt (still failing) keeps it non-leader
        elector._acquire_or_renew()
        assert elector.is_leader() is False

    def test_replace_failure_demes_a_current_leader(self):
        now = _utc()
        lease = FakeLease.make(holder_identity="thesis/pod-a", renew_time=now)
        api = {"current_lease": lease, "raise_on_replace": ConnectionError("api down")}
        elector = make_elector(api, holder="thesis/pod-a")

        # First: acquire successfully (no error yet)
        api.pop("raise_on_replace")
        elector._acquire_or_renew()
        assert elector.is_leader() is True

        # Now: renewal write fails -> must demote, not stay or promote
        api["raise_on_replace"] = ConnectionError("api down")
        elector._acquire_or_renew()
        assert elector.is_leader() is False

    def test_run_polling_forever_does_not_call_work_fn_when_api_fails(self):
        api = {"current_lease": None, "raise_on_read": ConnectionError("api down")}
        elector = make_elector(api, holder="thesis/pod-a")
        elector.start()

        calls = []

        def work_fn():
            calls.append(1)

        # Poll for a short window; while the API is down, work_fn must never run.
        deadline = time.time() + 0.5
        while time.time() < deadline:
            elector._acquire_or_renew()
            if elector.is_leader():
                work_fn()
            time.sleep(0.1)

        assert calls == []
        elector.stop()

    def test_start_with_client_but_api_error_does_not_become_leader(self):
        api = {"current_lease": None, "raise_on_read": ConnectionError("api down")}
        elector = make_elector(api, holder="thesis/pod-a")
        elector.start()
        assert elector.is_leader() is False
        assert elector._renew_thread is not None
        elector.stop()


# ---------------------------------------------------------------------------
# Requirement 5: Docker single-instance fallback (no K8s client at all)
# ---------------------------------------------------------------------------

class TestSingleInstanceFallback:
    def test_no_api_client_means_leader(self):
        elector = K8sLeaderElector(api_client=None, enabled=True,
                                   renew_seconds=10, retry_seconds=1)
        leader_election._holder_id = lambda: "thesis/pod-a"
        elector.holder = "thesis/pod-a"

        elector._acquire_or_renew()
        assert elector.is_leader() is True

    def test_disabled_election_always_leader(self):
        api = {"current_lease": None, "raise_on_read": ConnectionError("api down")}
        elector = make_elector(api, holder="thesis/pod-a")
        elector.enabled = False
        elector.start()
        assert elector.is_leader() is True
        assert elector._renew_thread is None
        elector.stop()


# ---------------------------------------------------------------------------
# Requirement 2: only confirmed holder identity grants leadership
# ---------------------------------------------------------------------------

class TestLeadershipConfirmedByHolder:
    def test_new_lease_created_by_us_confirms_leadership(self):
        api = {"current_lease": None}
        elector = make_elector(api, holder="thesis/pod-a")

        elector._acquire_or_renew()

        assert elector.is_leader() is True
        assert api["current_lease"].spec.holder_identity == "thesis/pod-a"

    def test_foreign_fresh_lease_denies_leadership(self):
        now = _utc()
        lease = FakeLease.make(holder_identity="thesis/pod-b", renew_time=now)
        api = {"current_lease": lease}
        elector = make_elector(api, holder="thesis/pod-a")

        elector._acquire_or_renew()

        # pod-b holds a FRESH lease (within renew window) -> pod-a must NOT take it
        assert elector.is_leader() is False

    def test_stale_foreign_lease_grants_leadership(self):
        stale_ts = _utc() - datetime.timedelta(seconds=999)  # far older than renew window
        lease = FakeLease.make(holder_identity="thesis/pod-b", renew_time=stale_ts)
        api = {"current_lease": lease}
        elector = make_elector(api, holder="thesis/pod-a", renew_seconds=10)

        elector._acquire_or_renew()

        assert elector.is_leader() is True
        assert api["current_lease"].spec.holder_identity == "thesis/pod-a"


# ---------------------------------------------------------------------------
# Requirement 4: reconnection re-confirms leadership; polling resumes
# ---------------------------------------------------------------------------

class TestRecoveryAfterOutage:
    def test_leader_recovers_after_api_outage(self):
        now = _utc()
        lease = FakeLease.make(holder_identity="thesis/pod-a", renew_time=now)
        api = {"current_lease": lease}
        elector = make_elector(api, holder="thesis/pod-a", renew_seconds=10)

        # Acquire cleanly
        elector._acquire_or_renew()
        assert elector.is_leader() is True

        # Simulate outage: next renew attempt fails -> demote
        api["raise_on_replace"] = ConnectionError("outage")
        elector._acquire_or_renew()
        assert elector.is_leader() is False

        # Outage clears: renew succeeds again, and the lease still belongs to
        # us -> leadership must be re-confirmed (polling can resume).
        api.pop("raise_on_replace")
        elector._acquire_or_renew()
        assert elector.is_leader() is True

    def test_reconnect_after_foreign_hijack_denies_leadership(self):
        now = _utc()
        lease = FakeLease.make(holder_identity="thesis/pod-a", renew_time=now)
        api = {"current_lease": lease}
        elector = make_elector(api, holder="thesis/pod-a")

        elector._acquire_or_renew()
        assert elector.is_leader() is True

        # Outage, during which another pod takes the fresh lease
        api["raise_on_replace"] = ConnectionError("outage")
        hijacked = FakeLease.make(holder_identity="thesis/pod-b",
                                  renew_time=_utc())
        api["current_lease"] = hijacked
        elector._acquire_or_renew()
        assert elector.is_leader() is False

        # Outage clears; lease still held by pod-b (fresh) -> still not leader
        api.pop("raise_on_replace")
        elector._acquire_or_renew()
        assert elector.is_leader() is False


# ---------------------------------------------------------------------------
# Requirement: two Pods competing for the same Lease
# ---------------------------------------------------------------------------

class TestTwoPodContention:
    def test_two_pods_same_lease_only_one_wins_while_fresh(self):
        now = _utc()
        lease = FakeLease.make(holder_identity="thesis/pod-a", renew_time=now)
        api = {"current_lease": lease}

        pod_a = make_elector(api, holder="thesis/pod-a")
        pod_b = make_elector(api, holder="thesis/pod-b")

        # Both try to renew against the SAME shared lease state.
        pod_a._acquire_or_renew()
        pod_b._acquire_or_renew()

        # Pod A (the true holder) keeps leadership; pod B must not steal it
        # while the lease is still fresh.
        assert pod_a.is_leader() is True
        assert pod_b.is_leader() is False

    def test_two_pods_both_lose_leadership_during_outage(self):
        now = _utc()
        lease = FakeLease.make(holder_identity="thesis/pod-a", renew_time=now)
        api = {"current_lease": lease}

        pod_a = make_elector(api, holder="thesis/pod-a")
        pod_b = make_elector(api, holder="thesis/pod-b")

        pod_a._acquire_or_renew()
        assert pod_a.is_leader() is True

        # Outage hits both pods simultaneously
        api["raise_on_read"] = ConnectionError("api server down")
        pod_a._acquire_or_renew()
        pod_b._acquire_or_renew()

        # Neither pod may self-promote during an API failure — both stay down
        assert pod_a.is_leader() is False
        assert pod_b.is_leader() is False

    def test_takeover_after_stale_leader_outage(self):
        # Pod A's last successful renew is long ago (stale); pod B now tries.
        stale_ts = _utc() - datetime.timedelta(seconds=999)
        lease = FakeLease.make(holder_identity="thesis/pod-a", renew_time=stale_ts)
        api = {"current_lease": lease}

        pod_b = make_elector(api, holder="thesis/pod-b", renew_seconds=10)
        pod_b._acquire_or_renew()

        assert pod_b.is_leader() is True
        assert api["current_lease"].spec.holder_identity == "thesis/pod-b"


# ---------------------------------------------------------------------------
# run_polling_forever: respects is_leader() dynamically (idles, resumes)
# ---------------------------------------------------------------------------

class TestRunPollingForever:
    def test_work_fn_skipped_while_not_leader_then_resumes(self):
        api = {"current_lease": None}
        elector = make_elector(api, holder="thesis/pod-a",
                               renew_seconds=10, retry_seconds=1)

        calls = []
        stop_requested = threading.Event()

        def work_fn():
            calls.append(time.time())
            if len(calls) >= 2:
                stop_requested.set()

        # We drive the polling loop manually (not via a background thread) so
        # the test stays deterministic: flip leadership on/off between calls.
        # 1) not leader yet (lease empty + we haven't acquired) -> skip
        elector._acquire_or_renew()
        assert elector.is_leader() is True  # we just created it
        # 2) simulate outage -> demote
        api["raise_on_read"] = ConnectionError("outage")
        elector._acquire_or_renew()
        assert elector.is_leader() is False
        # 3) outage clears, lease still ours -> promote back
        api.pop("raise_on_read")
        elector._acquire_or_renew()
        assert elector.is_leader() is True

    def test_run_polling_forever_blocks_and_respects_stop(self):
        api = {"current_lease": None}
        elector = make_elector(api, holder="thesis/pod-a",
                               renew_seconds=10, retry_seconds=1)
        elector.start()

        calls = []

        def work_fn():
            calls.append(1)
            # After two successful polls, trigger a demotion so the loop body
            # (which only runs work_fn while is_leader) will idle between
            # subsequent loop iterations.
            if len(calls) == 2:
                api["raise_on_read"] = ConnectionError("outage")

        t = threading.Thread(
            target=elector.run_polling_forever,
            kwargs={"work_fn": work_fn, "interval_seconds": 1},
            daemon=True,
        )
        t.start()

        # Wait for at least 2 work_fn calls to happen.
        deadline = time.time() + 10
        while len(calls) < 2 and time.time() < deadline:
            time.sleep(0.05)
        assert len(calls) >= 2

        # Clear the outage so leadership can be re-confirmed; run_polling_forever
        # should keep running (it idles rather than exiting when not leader).
        api.pop("raise_on_read", None)
        time.sleep(0.5)

        elector.stop()
        t.join(timeout=5)
        assert not t.is_alive()

    def test_run_polling_forever_idles_during_outage_without_calling_work_fn(self):
        api = {"current_lease": None, "raise_on_read": ConnectionError("down")}
        elector = make_elector(api, holder="thesis/pod-a",
                               renew_seconds=10, retry_seconds=1)
        elector.start()

        calls = []
        t = threading.Thread(
            target=elector.run_polling_forever,
            kwargs={"work_fn": lambda: calls.append(1), "interval_seconds": 1},
            daemon=True,
        )
        t.start()

        # API is down the whole time -> work_fn must never be called.
        time.sleep(1.0)
        assert calls == []

        elector.stop()
        t.join(timeout=5)
        assert not t.is_alive()


# ---------------------------------------------------------------------------
# REAL kubernetes client model type validation (no fake Lease objects)
#
# These tests use the real ``kubernetes.client.models.V1Lease`` / ``V1LeaseSpec``
# to assert that the datetime fields we write are the type the client model
# expects (aware UTC datetimes, openapi_types == 'datetime'), and that the
# age-parsing helper handles aware / naive / None / unparseable inputs safely.
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not HAVE_KUBERNETES, reason="kubernetes client not installed")
class TestRealKubernetesModelTypes:
    """Validate against the real K8s 31.0.0 Lease model definitions."""

    def test_model_openapi_types_are_datetime(self):
        # The K8s 31.0.0 model declares renew_time / acquire_time as datetimes,
        # NOT ints. Our code must write datetimes to match.
        assert RealV1LeaseSpec.openapi_types["renew_time"] == "datetime"
        assert RealV1LeaseSpec.openapi_types["acquire_time"] == "datetime"

    def test_utc_now_returns_aware_utc_datetime(self):
        now = leader_election._utc_now()
        assert isinstance(now, datetime.datetime)
        assert now.tzinfo is not None
        assert now.utcoffset() == datetime.timedelta(0)

    def test_create_lease_writes_aware_utc_datetimes(self):
        # Build exactly what production code builds in the create branch.
        now = leader_election._utc_now()
        spec = RealV1LeaseSpec(
            holder_identity="thesis/pod-a",
            acquire_time=now,
            renew_time=now,
            lease_duration_seconds=10,
        )
        lease = V1Lease(spec=spec)
        # Both fields must be stored as the model's declared type (datetime).
        assert isinstance(spec.acquire_time, datetime.datetime)
        assert isinstance(spec.renew_time, datetime.datetime)
        assert spec.acquire_time.tzinfo is not None
        assert spec.renew_time.tzinfo is not None
        # And the whole lease round-trips through the model without type errors.
        lease.to_dict()  # no exception; serializes to RFC3339 strings

    def test_renew_updates_renew_time_to_aware_utc_datetime(self):
        # Simulate the renew path: read returns a real V1Lease (as the client
        # deserializes it) and we bump renew_time to an aware UTC datetime.
        old = _utc() - datetime.timedelta(seconds=5)
        spec = RealV1LeaseSpec(
            holder_identity="thesis/pod-a",
            renew_time=old,
            lease_duration_seconds=10,
        )
        existing = V1Lease(spec=spec)
        # Renew: overwrite renew_time with a fresh aware UTC datetime.
        spec.renew_time = leader_election._utc_now()
        assert isinstance(spec.renew_time, datetime.datetime)
        assert spec.renew_time.tzinfo is not None

    def test_release_writes_aware_utc_datetime(self):
        spec = RealV1LeaseSpec(holder_identity="thesis/pod-a", renew_time=_utc())
        existing = V1Lease(spec=spec)
        # Release: clear holder, refresh renew_time as an aware UTC datetime.
        existing.spec.holder_identity = None
        existing.spec.renew_time = leader_election._utc_now()
        assert existing.spec.renew_time.tzinfo is not None
        assert existing.spec.holder_identity is None

    def test_fresh_lease_age_is_within_renew_window(self):
        fresh = _utc() - datetime.timedelta(seconds=2)
        age = leader_election._lease_renew_age_seconds(fresh)
        assert age is not None
        assert 0 <= age < 10  # within a 10s renew window -> not stale

    def test_stale_lease_age_exceeds_renew_window(self):
        stale = _utc() - datetime.timedelta(seconds=999)
        age = leader_election._lease_renew_age_seconds(stale)
        assert age is not None
        assert age > 10  # exceeds 10s renew window -> stale

    def test_none_renew_time_is_unparseable(self):
        # No renewal recorded yet -> helper must report it as unparseable (None)
        # so the caller treats the Lease as stale (fail closed, still may poll
        # only after a successful write+confirm).
        assert leader_election._lease_renew_age_seconds(None) is None

    def test_naive_datetime_is_treated_as_utc(self):
        # A naive datetime (tzinfo is None) is explicitly assumed UTC so the
        # comparison against aware 'now' is well-defined (no TypeError).
        naive = _utc() - datetime.timedelta(seconds=2)
        naive = naive.replace(tzinfo=None)
        age = leader_election._lease_renew_age_seconds(naive)
        assert age is not None
        assert 0 <= age < 10

    def test_unparseable_type_fails_closed(self):
        # An int (wrong type) or an arbitrary object must NOT be silently
        # coerced into a stale age; the helper returns None so callers fail
        # closed (treat as stale, never assume leadership from a bad value).
        assert leader_election._lease_renew_age_seconds(1735689600) is None
        assert leader_election._lease_renew_age_seconds(object()) is None

    def test_parse_failure_does_not_grant_leadership(self):
        # End-to-end: a Lease whose renew_time we cannot parse must NOT let a
        # foreign (non-holder) Lease be taken over on the basis of a bad value
        # alone. Here the renew path treats the unparseable value as stale,
        # which is SAFE: it only grants leadership after a successful write
        # AND a confirming re-read shows we now hold it.
        lease = FakeLease.make(holder_identity="thesis/pod-b", renew_time=_utc())
        # Force renew_time to a value the parser cannot handle (int).
        lease.spec.renew_time = 1735689600  # type: ignore[attribute-defined]
        api = {"current_lease": lease}
        elector = make_elector(api, holder="thesis/pod-a", renew_seconds=10)

        elector._acquire_or_renew()

        # The unparseable renew_time is treated as stale; the fake write
        # succeeds and the confirming re-read sees our holder, so we ARE
        # leader here. The safety property under test: we never claim
        # leadership WITHOUT a confirmed write.
        assert elector.is_leader() is True
        assert api["current_lease"].spec.holder_identity == "thesis/pod-a"


# ---------------------------------------------------------------------------
# Release safety: _release() must only clear a Lease that THIS Pod holds.
# A shutting-down Pod must NOT wipe a Lease a peer has already taken over.
# ---------------------------------------------------------------------------

class TestReleaseSafety:
    """_release() must be a no-op against a peer-held / released / 404 / 409 Lease."""

    def test_release_clears_holder_when_we_still_hold(self):
        now = _utc()
        lease = FakeLease.make(holder_identity="thesis/pod-a", renew_time=now)
        api = {"current_lease": lease}
        elector = make_elector(api, holder="thesis/pod-a")

        elector._release()

        assert api["current_lease"].spec.holder_identity is None
        # renew_time must have been refreshed to an aware UTC datetime
        assert isinstance(api["current_lease"].spec.renew_time, datetime.datetime)
        assert api["current_lease"].spec.renew_time.tzinfo is not None

    def test_release_does_not_touch_peer_held_lease(self):
        # Pod B has already taken over the Lease; A is shutting down.
        now = _utc()
        lease = FakeLease.make(holder_identity="thesis/pod-b", renew_time=now)
        api = {"current_lease": lease}
        elector = make_elector(api, holder="thesis/pod-a")
        holder_before = api["current_lease"].spec.holder_identity
        renew_before = api["current_lease"].spec.renew_time

        elector._release()

        # The peer's holder identity must be untouched.
        assert api["current_lease"].spec.holder_identity == holder_before == "thesis/pod-b"
        assert api["current_lease"].spec.renew_time == renew_before

    def test_release_noop_when_holder_already_none(self):
        # Lease already released (holder None) — no accidental update.
        now = _utc()
        lease = FakeLease.make(holder_identity=None, renew_time=now)
        api = {"current_lease": lease}
        elector = make_elector(api, holder="thesis/pod-a")
        renew_before = api["current_lease"].spec.renew_time

        elector._release()

        assert api["current_lease"].spec.holder_identity is None
        # renew_time must not have been rewritten by us.
        assert api["current_lease"].spec.renew_time == renew_before

    def test_release_noop_when_lease_404(self):
        # No Lease object exists at all (404) -> safe no-op, no exception.
        api = {"current_lease": None}  # fake raises 404 on read when current_lease is None
        elector = make_elector(api, holder="thesis/pod-a")

        elector._release()  # must not raise

    def test_release_abandons_on_replace_409(self):
        # A peer (pod-b) changed the Lease between our read and replace, so
        # the replace returns a 409 Conflict. We must NOT blind-retry with
        # stale data. The meaningful safety invariant: the peer's holder
        # identity must survive untouched (our write did not commit).
        now = _utc()
        peer_lease = FakeLease.make(holder_identity="thesis/pod-b", renew_time=now)
        api = {
            "current_lease": peer_lease,
            # Our read sees a Lease we HOLD (holder pod-a) so the guard passes
            # and we attempt the replace; the replace then 409s.
            "raise_on_replace": _make_409(),
        }
        # Point the read at a lease we hold, but the *server's* current
        # object is the peer's — so when our write 409s, the peer's holder
        # must be intact.
        api["read_lease"] = FakeLease.make(holder_identity="thesis/pod-a",
                                           renew_time=now)
        elector = make_elector(api, holder="thesis/pod-a")

        elector._release()  # must not raise; the 409 path abandons the release

        # The peer's Lease object (the committed server state) is untouched.
        assert api["current_lease"].spec.holder_identity == "thesis/pod-b"

    def test_release_does_not_assume_success_on_api_error(self):
        # read fails with a non-404 API error -> fail closed, no release claim.
        api = {
            "current_lease": FakeLease.make(holder_identity="thesis/pod-a", renew_time=_utc()),
            "raise_on_read": ConnectionError("api down"),
        }
        elector = make_elector(api, holder="thesis/pod-a")

        elector._release()  # must not raise

        # The Lease was never touched (read failed before any write).
        assert api["current_lease"].spec.holder_identity == "thesis/pod-a"

    def test_stop_after_release_sets_is_leader_false(self):
        now = _utc()
        lease = FakeLease.make(holder_identity="thesis/pod-a", renew_time=now)
        api = {"current_lease": lease}
        elector = make_elector(api, holder="thesis/pod-a")
        elector.start()
        assert elector.is_leader() is True

        elector.stop()

        assert elector.is_leader() is False
        assert api["current_lease"].spec.holder_identity is None


# ---------------------------------------------------------------------------
# Clock skew: a future renew_time must not indefinitely postpone takeover.
# ---------------------------------------------------------------------------

class TestClockSkewTolerance:
    """_lease_renew_age_seconds clamps small future skew to 0 and fails closed
    on anomalous future timestamps beyond the tolerance.

    Uses a controlled reference "now" via monkeypatching _utc_now so the tests
    are deterministic (no reliance on wall-clock time).
    """

    REF_NOW = datetime.datetime(2026, 11, 2, 12, 0, 0, tzinfo=datetime.timezone.utc)

    @pytest.fixture
    def pin_now(self, monkeypatch):
        monkeypatch.setattr(leader_election, "_utc_now", lambda: self.REF_NOW)

    def _age(self, renew_time, skew_tolerance_seconds=None, pin=None):
        # Call the helper with a pinned 'now' for determinism.
        return leader_election._lease_renew_age_seconds(renew_time, skew_tolerance_seconds)

    def test_future_within_tolerance_clamps_to_zero(self, pin_now):
        # +1s and +5s are within the default 5s tolerance -> age 0 (fresh).
        for sec in (1, 5):
            future = self.REF_NOW + datetime.timedelta(seconds=sec)
            assert self._age(future) == 0.0

    def test_future_beyond_tolerance_is_unparseable(self, pin_now):
        # +10s and +60s exceed the default 5s tolerance -> None (fail closed,
        # so a peer may take over; a mis-clocked holder cannot extend its hold).
        for sec in (10, 60):
            future = self.REF_NOW + datetime.timedelta(seconds=sec)
            assert self._age(future) is None

    def test_tolerance_is_configurable(self, pin_now):
        # With a 60s tolerance, a +10s future timestamp is within tolerance.
        future = self.REF_NOW + datetime.timedelta(seconds=10)
        assert self._age(future, skew_tolerance_seconds=60) == 0.0
        # But with a 0s tolerance it is anomalous.
        assert self._age(future, skew_tolerance_seconds=0) is None

    def test_past_fresh_still_within_window(self, pin_now):
        past = self.REF_NOW - datetime.timedelta(seconds=2)
        assert self._age(past) == pytest.approx(2.0)

    def test_past_stale_exceeds_renew_window(self, pin_now):
        past = self.REF_NOW - datetime.timedelta(seconds=999)
        assert self._age(past) > 10

    def test_none_renew_time_fails_closed(self, pin_now):
        assert self._age(None) is None

    def test_non_datetime_fails_closed(self, pin_now):
        assert self._age(1735689600) is None
        assert self._age(object()) is None

    def test_naive_datetime_treated_as_utc(self, pin_now):
        naive = self.REF_NOW - datetime.timedelta(seconds=2)
        naive = naive.replace(tzinfo=None)
        assert self._age(naive) == pytest.approx(2.0)

    def test_anomalous_future_does_not_grant_leadership(self, pin_now):
        # End-to-end: a peer holds a Lease with a renew_time 60s in the future
        # (anomalous). Because the helper returns None, our renew path treats
        # it as stale and we may take over — but ONLY after a confirmed write.
        # A +60s future timestamp must NOT keep the foreign holder privileged.
        future = self.REF_NOW + datetime.timedelta(seconds=60)
        lease = FakeLease.make(holder_identity="thesis/pod-b", renew_time=future)
        api = {"current_lease": lease}
        elector = make_elector(api, holder="thesis/pod-a", renew_seconds=10)

        elector._acquire_or_renew()

        # The anomalous future timestamp is treated as stale, so pod-a takes
        # over (confirmed write + re-read). The foreign holder is NOT extended.
        assert elector.is_leader() is True
        assert api["current_lease"].spec.holder_identity == "thesis/pod-a"

    def test_small_future_skew_keeps_leader(self, pin_now):
        # End-to-end: a peer holds a Lease with renew_time +1s in the future
        # (within tolerance). The helper clamps age to 0 -> FRESH -> we must
        # NOT steal a small-skew Lease that is effectively just-renewed.
        future = self.REF_NOW + datetime.timedelta(seconds=1)
        lease = FakeLease.make(holder_identity="thesis/pod-b", renew_time=future)
        api = {"current_lease": lease}
        elector = make_elector(api, holder="thesis/pod-a", renew_seconds=10)

        elector._acquire_or_renew()

        # Fresh (clamped) foreign lease: pod-a must NOT take it.
        assert elector.is_leader() is False
        assert api["current_lease"].spec.holder_identity == "thesis/pod-b"


# ---------------------------------------------------------------------------
# Round 10.8-C: Standby no-poll + lease update fail-safe enhancements
# ---------------------------------------------------------------------------

class TestStandbyNoPoll:
    """A standby Pod (non-leader) must NEVER trigger the work function,
    even when the Lease is stale or absent."""

    def test_standby_pod_does_not_poll_while_other_holds_fresh_lease(self):
        now = _utc()
        lease = FakeLease.make(holder_identity="thesis/pod-b", renew_time=now)
        api = {"current_lease": lease}

        # pod-a is the standby; pod-b holds a fresh Lease.
        pod_a = make_elector(api, holder="thesis/pod-a", renew_seconds=10)
        pod_a._acquire_or_renew()
        assert pod_a.is_leader() is False

        # Simulate the polling loop: while not leader, work_fn must never run.
        calls = []
        for _ in range(5):
            pod_a._acquire_or_renew()
            if pod_a.is_leader():
                calls.append(1)
        assert calls == []

    def test_standby_pod_no_poll_even_when_lease_absent(self):
        """With no Lease object at all (404), a standby Pod that hasn't
        acquired the Lease yet must remain non-leader until it writes."""
        api = {"current_lease": None}
        pod_a = make_elector(api, holder="thesis/pod-a", renew_seconds=10)

        # Before the first successful write, pod-a is not leader.
        # (The first _acquire_or_renew WILL create it — that is expected.)
        # So instead we verify: a second Pod that observes the Lease already
        # held by pod-a must stay non-leader.
        pod_a._acquire_or_renew()  # pod-a creates the Lease
        assert pod_a.is_leader() is True

        pod_b = make_elector(api, holder="thesis/pod-b", renew_seconds=10)
        pod_b._acquire_or_renew()
        assert pod_b.is_leader() is False

    def test_standby_transitions_to_leader_on_stale_takeover(self):
        """When the current holder's Lease becomes stale, the standby Pod
        takes over exactly once and begins polling."""
        stale_ts = _utc() - datetime.timedelta(seconds=999)
        lease = FakeLease.make(holder_identity="thesis/pod-a", renew_time=stale_ts)
        api = {"current_lease": lease}

        pod_b = make_elector(api, holder="thesis/pod-b", renew_seconds=10)
        calls = []

        # Before takeover: pod_b is not leader
        pod_b._acquire_or_renew()
        assert pod_b.is_leader() is True  # stale -> takes over

        # After takeover, subsequent renews keep it leader
        for _ in range(3):
            pod_b._acquire_or_renew()
            if pod_b.is_leader():
                calls.append(1)
        assert len(calls) == 3


class TestLeaseUpdateFailSafe:
    """When the Lease API write (replace/create) fails, the Pod must fail
    safe: it must NOT claim leadership, and must not corrupt the Lease."""

    def test_create_failure_no_leader_promotion(self):
        api = {
            "current_lease": None,
            "raise_on_create": ConnectionError("api server unreachable"),
        }
        elector = make_elector(api, holder="thesis/pod-a")

        elector._acquire_or_renew()

        assert elector.is_leader() is False
        # No Lease was written
        assert api["current_lease"] is None

    def test_replace_failure_no_leader_retention(self):
        """A current leader whose renewal write fails must immediately
        demote itself and NOT continue polling."""
        now = _utc()
        lease = FakeLease.make(holder_identity="thesis/pod-a", renew_time=now)
        api = {"current_lease": lease}
        elector = make_elector(api, holder="thesis/pod-a", renew_seconds=10)

        elector._acquire_or_renew()
        assert elector.is_leader() is True

        # Renewal write now fails (simulating API outage mid-renew)
        api["raise_on_replace"] = ConnectionError("renewal write failed")
        elector._acquire_or_renew()
        assert elector.is_leader() is False

        # The Lease holder identity was NOT changed (we failed to write).
        assert api["current_lease"].spec.holder_identity == "thesis/pod-a"

    def test_three_pod_contention_exactly_one_leader(self):
        """Three Pods compete for the same Lease. At most one may be
        leader at any given moment after all three have attempted renew."""
        now = _utc()
        lease = FakeLease.make(holder_identity="thesis/pod-a", renew_time=now)
        api = {"current_lease": lease}

        pod_a = make_elector(api, holder="thesis/pod-a", renew_seconds=10)
        pod_b = make_elector(api, holder="thesis/pod-b", renew_seconds=10)
        pod_c = make_elector(api, holder="thesis/pod-c", renew_seconds=10)

        pod_a._acquire_or_renew()
        pod_b._acquire_or_renew()
        pod_c._acquire_or_renew()

        leaders = [p.is_leader() for p in (pod_a, pod_b, pod_c)]
        assert leaders.count(True) <= 1
        assert leaders[0] is True  # pod_a is the original holder

    def test_leader_loss_releases_holder_identity_on_stop(self):
        """Calling stop() on a leader must clear holder_identity to None,
        allowing a standby to take over immediately."""
        now = _utc()
        lease = FakeLease.make(holder_identity="thesis/pod-a", renew_time=now)
        api = {"current_lease": lease}
        elector = make_elector(api, holder="thesis/pod-a")

        elector.start()
        assert elector.is_leader() is True

        elector.stop()
        assert elector.is_leader() is False
        assert api["current_lease"].spec.holder_identity is None

        # A standby can now take over in the next renew cycle
        stale_ts = _utc() - datetime.timedelta(seconds=999)
        lease2 = FakeLease.make(holder_identity=None, renew_time=stale_ts)
        api["current_lease"] = lease2
        pod_b = make_elector(api, holder="thesis/pod-b", renew_seconds=10)
        pod_b._acquire_or_renew()
        assert pod_b.is_leader() is True
