from utilities.SDAPI_useful_functions import *
import re

logStreamName = "MA13_raw-ingestion_logs"

put_log_in_events(LOGGROUPNAME, logStreamName, "Inizio esecuzione job")

today = datetime.now()
formatted_today = today.strftime('%Y%m%d')

name_aws = 'possession_events'
prefix = f'SDAPI/MA13_{name_aws}/'

sql_query_from_MA1 = f"""
                SELECT
                    ma1.game_opid,
                    ma1.game_id,
                    ma1.game_date,
                    ma1.competition_opid,
                    ma1.competition_id,
                    ma1.competition_name,
                    ma1.season_opid,
                    ma1.season_id,
                    ma1.home_team_opid,
                    ma1.home_team_name,
                    ma1.away_team_opid,
                    ma1.away_team_name,
                    ma1.last_modified
                FROM opta.ma1_detailed_fixtures_and_results ma1
                WHERE ma1.side = 'Home'
                AND ma1.season_opid = 2019;
            """
# sql_query_from_MA1_monday = """
#                             SELECT
#                                 ma1.game_opid,
#                                 ma1.game_id,
#                                 ma1.game_date,
#                                 ma1.competition_opid,
#                                 ma1.competition_id,
#                                 ma1.competition_name,
#                                 ma1.season_opid,
#                                 ma1.season_id,
#                                 ma1.home_team_opid,
#                                 ma1.home_team_name,
#                                 ma1.away_team_opid,
#                                 ma1.away_team_name,
#                                 ma1.last_modified
#                             FROM opta.ma1_detailed_fixtures_and_results ma1
#                             JOIN (
#                                 SELECT DISTINCT game_id
#                                 FROM opta.mar_match_reference
#                                 WHERE update_date >= (
#                                     SELECT MAX(update_date) - INTERVAL '8' DAY
#                                     FROM opta.mar_match_reference
#                                 )
#                             ) mar ON ma1.game_id = mar.game_id
#                             WHERE ma1.side = 'Home'
#                             AND ma1.season_opid < 2023;
# """

# common_part_from_MA1 = """
#                 SELECT
#                     ma1.game_opid,
#                     ma1.game_id,
#                     ma1.game_date,
#                     ma1.competition_opid,
#                     ma1.competition_id,
#                     ma1.competition_name,
#                     ma1.season_opid,
#                     ma1.season_id,
#                     ma1.home_team_opid,
#                     ma1.home_team_name,
#                     ma1.away_team_opid,
#                     ma1.away_team_name,
#                     ma1.last_modified
#                 FROM opta.ma1_detailed_fixtures_and_results ma1
#                 JOIN (
#                     SELECT DISTINCT game_id
#                     FROM opta.mar_match_reference
#                     WHERE update_date {update_date_condition}
#                 ) mar ON ma1.game_id = mar.game_id
#                 WHERE ma1.side = 'Home'
#                 AND ma1.season_opid {season_opid_condition};
#             """

# sql_query_from_MA1 = common_part_from_MA1.format(
#                     update_date_condition = 
#                     """= (
#                             SELECT MAX(update_date)
#                             FROM opta.mar_match_reference
#                         )""",
#                     season_opid_condition =
#                     ">= 2023")

# sql_query_from_MA1_monday = common_part_from_MA1.format(
#                     update_date_condition = 
#                     """>= (
#                             SELECT MAX(update_date) - INTERVAL '8' DAY
#                             FROM opta.mar_match_reference
#                         )""",
#                     season_opid_condition =
#                     "< 2023")

if today.weekday() == 0:
    query_execution = f"{sql_query_from_MA1.replace(';', '')}\nUNION ALL\n{sql_query_from_MA1_monday}"
else:
    query_execution = sql_query_from_MA1

query_execution_df = from_query_to_df(query_execution, DATABASE, OUTPUT_LOCATION) 
print_and_display(query_execution_df, should_print=False)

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
for numero_blocco, list_matches in enumerate(query_execution_df['game_id']):
    list_matches_query = list_matches
    function_read_results_mappings_fixture = pagination_function(feed = 'MA13', pgSz = 1000, id_list=list_matches_query, all_pages = True)
    feed_text = function_read_results_mappings_fixture[1]
    if '<possessionEvents' in feed_text:
        feed_text_dict_files = {find_pattern(feed_text): feed_text}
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
    else:
        tot_match += 1
        put_log_in_events(LOGGROUPNAME, logStreamName, f"[{round((tot_match)/len(query_execution_df)*100, 2)}%] [{tot_match}/{len(query_execution_df)}], Query error")
        
put_log_in_events(LOGGROUPNAME, logStreamName, "Fine esecuzione job")