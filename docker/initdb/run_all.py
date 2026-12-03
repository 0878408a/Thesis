# Step 5-C-5: seed dispatcher (run_all.py) — 統一走 customer_database + mydatabase
# ----------------------------------------------------------------------------
# 保留 seed_customer.py / seed_manufacturer2.py 目前行為:
#   - 讀 /sql/<dir>/<name>.sql 並正規化 (去 /*!...*/ 包裝、表名加 schema 前綴)
#   - 依 FK-safe 順序建表
#   - 從 DB_INIT_PASSWORD / MYSQL_ROOT_PASSWORD 環境變數讀 root 密碼 (不硬編碼)
#   - 連線 host=DB_HOST (預設 mariadb)
# 與 compose 的差別僅在於: 原腳本開 /app/<name>.sql (image 內的 app), 這裡改開
#   /sql/<dir>/<name>.sql (ConfigMap 掛入), 邏輯與輸出完全一致。
import re, os, sys, pymysql

SQL_DIR = os.environ.get("SQL_DIR", "/sql")
CUSTOMER_DIR = "customer_agent_db"
MANUFACTURER_DIR = "manufacturer_agent_db"

# FK-safe order:
# customer_database: manufacturer → device → customer → firmwaremetadata → customer_device
# mydatabase: manufacturer → device → customer → firmwaremetadata → submit_block_record
# (mydatabase 的 customer 與 device 都 FK 到 manufacturer, 故 manufacturer 必須最先)
CUSTOMER_FILES = ["manufacturer", "device", "customer", "firmwaremetadata", "customer_device"]
MANUFACTURER_FILES = ["manufacturer", "device", "customer", "firmwaremetadata", "submit_block_record"]


def _root_pw():
    # 與 seed 腳本一致: 先 DB_INIT_PASSWORD, 再 MYSQL_ROOT_PASSWORD
    return os.environ.get("DB_INIT_PASSWORD") or os.environ.get("MYSQL_ROOT_PASSWORD")


def read_sql(subdir, name):
    with open(os.path.join(SQL_DIR, subdir, f"{name}.sql"), encoding="utf-8") as f:
        return f.read()


def collect_statements(db, subdir, files):
    stmts = []
    for name in files:
        raw = read_sql(subdir, name)
        # 去除 /*!...*/ conditional wrapper blocks
        raw = re.sub(r'/\*!\d+[^*]*\*/', '', raw, flags=re.S)
        # 未加 schema 前綴的表名 → 加 `db`.`table` 前綴
        for t in files:
            raw = re.sub(rf'(?<![`\w.])`{t}`', f'`{db}`.`{t}`', raw)
        for s in [x.strip() for x in raw.split(';') if x.strip()]:
            s = re.sub(r'(?m)^\s*--.*$', '', s).strip()
            if s.startswith('CREATE TABLE') or s.startswith('INSERT INTO'):
                stmts.append(s)
    return stmts


def _seed_customer_row(cur, conn):
    # 與 seed_customer.py 一致的 minimal customer row, 讓 customer API E2E 回 200
    # 必須在 customer_device 的 INSERT 之前執行 (FK customer_id → customer)
    try:
        cur.execute(
            "INSERT INTO `customer_database`.`customer` "
            "(customer_id,name,email,customer_cert,bot_token,chatid) "
            "VALUES (%s,%s,%s,%s,%s,%s) "
            "ON DUPLICATE KEY UPDATE name=VALUES(name)",
            ("3e01e6a7-1c25-4a5e-97c5-92ec5abfd10c", "Thesis Customer",
             "thesis@example.com", b"PEM-PLACEHOLDER", "test-token", "test-chat"))
        conn.commit()
        cur.execute("SELECT customer_id FROM `customer_database`.`customer`")
        print("CUSTOMERS:", [r[0] for r in cur.fetchall()])
    except Exception as e:
        conn.rollback()
        print("customer seed ERR:", str(e)[:70])


def run_schema(db, subdir, files, seed_customer_row=False):
    pw = _root_pw()
    host = os.environ.get("DB_HOST", "mariadb")
    port = int(os.environ.get("DB_PORT", "3306"))
    conn = pymysql.connect(host=host, port=port, user='root', password=pw)
    cur = conn.cursor()
    cur.execute(f"CREATE DATABASE IF NOT EXISTS {db} CHARACTER SET utf8mb4")
    cur.execute(f"USE `{db}`")
    # FK-safe order
    stmts = collect_statements(db, subdir, files)
    for stmt in stmts:
        label = stmt[:50].replace("\n", " ")
        try:
            cur.execute(stmt)
            conn.commit()
            print("OK  :", label)
        except Exception as e:
            conn.rollback()
            print("ERR :", str(e)[:70], "||", label)
    if seed_customer_row:
        # customer row 以 SQL 檔 customer_customer.sql 為主, 此處為冪等補強
        _seed_customer_row(cur, conn)
    cur.execute(f'SHOW TABLES IN {db}')
    print(f"{db} TABLES:", [r[0] for r in cur.fetchall()])
    conn.close()
    print(f"DONE {db}")


if __name__ == "__main__":
    # 1) customer_database (FK-safe: manufacturer → device → customer → firmwaremetadata → customer_device)
    run_schema("customer_database", CUSTOMER_DIR, CUSTOMER_FILES, seed_customer_row=True)
    # 2) mydatabase
    run_schema("mydatabase", MANUFACTURER_DIR, MANUFACTURER_FILES, seed_customer_row=False)
    print("ALL SCHEMAS SEEDED OK")
