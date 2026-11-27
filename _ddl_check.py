import duckdb

conn = duckdb.connect(':memory:')
ddl = open('sql/02_core/01_create_core_schema.sql').read()
ok = 0
for i, stmt in enumerate(ddl.split(';')):
    s = stmt.strip()
    if not s:
        continue
    try:
        conn.execute(s)
        ok += 1
    except Exception as e:
        print(f'FAILED stmt #{i}:')
        print(repr(s[:90]))
        print('ERROR:', str(e).splitlines()[0])
        break
else:
    print(f'All {ok} statements executed OK')

print('dim_date rows:', conn.execute('SELECT COUNT(*) FROM dim_date').fetchone()[0])
print('sample:', conn.execute(
    "SELECT date_key, full_date, year_quarter, is_quarter_end FROM dim_date ORDER BY date_key DESC LIMIT 4"
).fetchall())
print('Tables:', [r[0] for r in conn.execute('SHOW TABLES').fetchall()])
views = conn.execute("SELECT view_name FROM duckdb_views() WHERE schema_name='main'").fetchall()
print('Views:', [r[0] for r in views])
print('dim_regulator:', conn.execute('SELECT COUNT(*) FROM dim_regulator').fetchone()[0])
print('dim_peer_group:', conn.execute('SELECT COUNT(*) FROM dim_peer_group').fetchone()[0])
