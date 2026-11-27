import duckdb

c = duckdb.connect(':memory:')

# DuckDB doesn't actually need auto-increment - the ETL uses natural keys
# Let's just use BIGINT and handle it via application logic
test_ddl = '''
CREATE TABLE dim_bank_simple (
    bank_key BIGINT PRIMARY KEY,
    rssd_id INTEGER NOT NULL UNIQUE,
    institution_name VARCHAR(255) NOT NULL
);
'''
try:
    c.execute(test_ddl)
    print("Simple schema with BIGINT PRIMARY KEY works fine in DuckDB")
    c.execute("INSERT INTO dim_bank_simple VALUES (1, 12345, 'Test Bank')")
    print("Insert works:", c.execute("SELECT * FROM dim_bank_simple").fetchone())
except Exception as e:
    print("FAIL:", e)