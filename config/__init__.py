try:
    import MySQLdb  # noqa: F401  (mysqlclient, if installed)
except ImportError:
    try:
        import pymysql
        pymysql.version_info = (2, 2, 1, "final", 0)
        pymysql.install_as_MySQLdb()
    except ImportError:
        pass
