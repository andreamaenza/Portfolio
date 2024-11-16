from utilities.SDAPI_useful_functions import *

sql_query_from_mappings = """
                            SELECT *
                            FROM opta.mappings;
                        """

query_execution_from_mappings_df = from_query_to_df(sql_query_from_mappings, DATABASE, OUTPUT_LOCATION)
print_and_display(query_execution_from_mappings_df, should_print=False)

sql_query_from_MA1 = """
                WITH concatenated_data AS (
                            SELECT 
                                    game_id as sdapi_id, 
                                    game_opid as opta_id,
                                    'fixture' as entity_type
                            FROM opta.ma1_detailed_fixtures_and_results
                            UNION ALL
                            SELECT
                                    competition_id as sdapi_id,
                                    cast(cast(competition_opid as int) as varchar) as opta_id,
                                    'competition' as entity_type
                            FROM opta.ma1_detailed_fixtures_and_results
                            UNION ALL
                            SELECT
                                    team_id as sdapi_id,
                                    team_opid as opta_id,
                                    'contestant' as entity_type
                            FROM opta.ma1_detailed_fixtures_and_results
                            UNION ALL
                            SELECT
                                    opponent_id as sdapi_id,
                                    opponent_opid as opta_id,
                                    'contestant' as entity_type
                            FROM opta.ma1_detailed_fixtures_and_results)
                        SELECT distinct
                            sdapi_id,
                            coalesce(opta_id, '-1') as opta_id,
                            entity_type
                        FROM concatenated_data;
            """

query_execution_from_MA1_df = from_query_to_df(sql_query_from_MA1, DATABASE, OUTPUT_LOCATION)
query_execution_from_MA1_df = query_execution_from_MA1_df.sort_values(by=['entity_type', 'opta_id','sdapi_id']).reset_index(drop=True)
print_and_display(query_execution_from_MA1_df, should_print=False)
# Aggiornamento per vedere se hanno risolto null di qualche mapping
confronto_contestant_fixture_df = pd.DataFrame()

for i in ['fixture', 'contestant']:
    if i == 'fixture':
        keyword = 'games'
    else:
        keyword = f'{i}s'

    contestant_fixture_list = list(query_execution_from_MA1_df[(query_execution_from_MA1_df['opta_id'] == '-1')&(query_execution_from_MA1_df['entity_type'] == i)]['sdapi_id'])
    filtered_list_contestant_fixture = [x for x in contestant_fixture_list if x is not None]
    check_adjuste_mapping_contestant_fixture_df = mappings_function(filtered_list_contestant_fixture, f'Mappings_{i}')

    check_adjuste_mapping_contestant_fixture_df.rename(columns={'mapping_uuid':'sdapi_id'}, inplace=True)
    confronto_contestant_fixture = query_execution_from_MA1_df.merge(check_adjuste_mapping_contestant_fixture_df[['sdapi_id', f'suppliers_entityId_{keyword}']], on='sdapi_id')

    confronto_contestant_fixture['opta_id'] = confronto_contestant_fixture.apply(lambda row: row[f'suppliers_entityId_{keyword}'] if not pd.isna(row[f'suppliers_entityId_{keyword}']) else row['opta_id'], axis=1)

    confronto_contestant_fixture.drop(columns=f'suppliers_entityId_{keyword}', inplace=True)

    confronto_contestant_fixture_df = pd.concat([confronto_contestant_fixture_df, confronto_contestant_fixture])

query_execution_from_MA1_df = pd.concat([query_execution_from_MA1_df[query_execution_from_MA1_df['opta_id']!='-1'], 
                                        query_execution_from_MA1_df[query_execution_from_MA1_df['sdapi_id'].isnull()],
                                        confronto_contestant_fixture_df]).sort_values(by=['entity_type', 'opta_id','sdapi_id']).reset_index(drop=True)
print_and_display(query_execution_from_MA1_df, should_print=False)

new_add = query_execution_from_MA1_df[~query_execution_from_MA1_df['sdapi_id'].isin(list(query_execution_from_mappings_df['sdapi_id']))].reset_index(drop=True)
print_and_display(new_add, should_print=True, description="Nuove aggiunte")

updated_mappings = query_execution_from_mappings_df.merge(query_execution_from_MA1_df, on = ['sdapi_id', 'entity_type'], how = 'outer')
updated_mappings['opta_id_y'] = updated_mappings.apply(lambda row: row['opta_id_x'] if pd.isna(row['opta_id_y']) else row['opta_id_y'], axis=1)
updated_mappings.drop(columns='opta_id_x', inplace=True)
updated_mappings.rename(columns={'opta_id_y':'opta_id'}, inplace=True)
updated_mappings = updated_mappings[['sdapi_id', 'opta_id', 'entity_type']]
updated_mapping = updated_mappings.sort_values(by=['entity_type', 'opta_id', 'sdapi_id']).reset_index(drop=True)
print_and_display(updated_mapping, should_print=False)

S3_RESOURCE.Bucket(DESTINATION_BUCKET_GOLD_NAME).put_object(Key="SDAPI/Mappings/Mappings.parquet",Body=updated_mapping.to_parquet())