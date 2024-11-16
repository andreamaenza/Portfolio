from utilities.SDAPI_useful_functions import *
import re

logStreamName = "MA2_raw-ingestion_logs"

put_log_in_events(LOGGROUPNAME, logStreamName, "Inizio esecuzione job")

today = datetime.now()
formatted_today = today.strftime('%Y%m%d')

name_aws = 'stats'
prefix = f'SDAPI/MA2_{name_aws}/'
to_be_updated_file_location = f'SDAPI/MAR_match_reference/matches_log/to_be_updated_matches_{formatted_today}.txt'

response_filename = S3_CLIENT.get_object(Bucket=DESTINATION_BUCKET_RAW_NAME, Key = to_be_updated_file_location)
filename_to_be_updated_gold = response_filename['Body'].read().decode('utf-8')
last_matches = filename_to_be_updated_gold.replace('\n', f"', \n" + "\t"*8 + "'")

sql_query_from_MA1 = f"""
                SELECT
                    game_opid,
                    game_id,
                    game_date,
                    competition_opid,
                    competition_id,
                    competition_name,
                    season_opid,
                    season_id,
                    home_team_opid,
                    home_team_name,
                    away_team_opid,
                    away_team_name,
                    last_modified
                FROM opta.ma1_detailed_fixtures_and_results
                WHERE 
                    side = 'Home' and
                    game_id in (
                                '{last_matches}'
                                );
            """

query_execution_df = from_query_to_df(sql_query_from_MA1, DATABASE, OUTPUT_LOCATION) 
print_and_display(query_execution_df, should_print=True)

def shift_left_with_tab_removal(text, add=False):
    lines = text.split('\n')
    for i, line in enumerate(lines):
        if add == True:
            lines[i] = '\t'+ line
        else:
            if line.startswith('\t'):
                lines[i] = line[1:]
    return '\n'.join(lines)

def find_pattern(string):
    pattern = r"<matchInfo id=\"([a-zA-Z0-9]+)\""
    matches = re.findall(pattern, string)
    return matches[0]

today = datetime.now()
feed_text_dict_files = {}
tot_match = 0

for numero_blocco, list_matches in enumerate(ottieni_blocchi(query_execution_df['game_id'].head(51))):
    list_matches_query = ','.join(list(list_matches))
    function_read_results_mappings_fixture = pagination_function(feed = 'MA2_detailed_update', pgSz = 1000, id_list=list_matches_query, all_pages = True)
    feed_text = function_read_results_mappings_fixture[1]
    
    feed_text_replaced = feed_text.replace('<matchesStats>\n', '')
    feed_text_list = feed_text_replaced.split('\n\t</matchStats>\n')
    
    if len(feed_text_list) > 1:
        feed_text_list = feed_text_list[:-1]
        feed_text_list_files = [shift_left_with_tab_removal(i) +'\n</matchStats>' for i in feed_text_list]
        log_file = feed_text
    else:
        log_file = '<matchesStats>\n'+shift_left_with_tab_removal(feed_text, add=True)+'\n<matchesStats>'

    S3_RESOURCE.Bucket(DESTINATION_BUCKET_RAW_NAME).put_object(Key=f"{prefix}MA2_stats_logs/{today.strftime('%Y%m%d')}/to_be_updated_matches_{numero_blocco+1}.xml",Body=log_file)
    feed_text_dict_files = {find_pattern(files): files for files in feed_text_list_files}
    dizzi_df = pd.DataFrame(list(feed_text_dict_files.items()), columns=['game_id', 'text'])
    ids = list(feed_text_dict_files.keys())
    rows = query_execution_df[query_execution_df['game_id'].isin(ids)][['game_id', 'game_opid', 'season_opid', 'competition_opid']]
    merge_df = rows.merge(dizzi_df, on='game_id')
    merge_df['season_opid'] = merge_df['season_opid'].astype(float).astype(int).astype(str)
    merge_df['competition_opid'] = merge_df['competition_opid'].astype(float).astype(int).astype(str)
    
    for conta_match, row in merge_df.iterrows():
        filename = f"{prefix}{row['season_opid']}/srml-{row['competition_opid']}-{row['season_opid']}-{row['game_opid']}-{row['game_id']}-{name_aws}.xml"
        put_log_in_events(LOGGROUPNAME, logStreamName, f"[{round((tot_match+1)/len(query_execution_df)*100, 2)}%] [{tot_match+1}/{len(query_execution_df)}], Item = {filename}")
        S3_RESOURCE.Bucket(DESTINATION_BUCKET_RAW_NAME).put_object(Key=filename,Body=row['text'])
        tot_match += 1
        
put_log_in_events(LOGGROUPNAME, logStreamName, "Fine esecuzione job")