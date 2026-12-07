from dal_client import query as dal

tables = [
    'usr_cross_data.hr_executive_proteus'
]

# Проверка готовности таблиц через DAL
for table in tables:
    try:
        df = dal.get_df(
            datasource='gp',
            query=f'SELECT 1 FROM {table} LIMIT 1',
        )
        if df.empty:
            raise Exception(f'Table {table} is empty or not ready')
    except Exception as e:
        raise Exception(f'Table {table} is not ready: {str(e)}')

print('All tables are ready')