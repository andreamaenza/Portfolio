from utilities.SDAPI_useful_functions import *
import re

logStreamName = "MA2_stats-update_logs"

put_log_in_events(LOGGROUPNAME, logStreamName, "Inizio esecuzione job")

today = datetime.now()
formatted_today = today.strftime('%Y%m%d')

name_aws = 'stats'
prefix_aws = f'SDAPI/MA2_{name_aws}/'
to_be_updated_file_location = f'SDAPI/MAR_match_reference/matches_log/to_be_updated_matches_{formatted_today}.txt'

response_filename = S3_CLIENT.get_object(Bucket=DESTINATION_BUCKET_RAW_NAME, Key = to_be_updated_file_location)
filename_to_be_updated_gold = response_filename['Body'].read().decode('utf-8')
last_matches = filename_to_be_updated_gold.split('\n')
last_matches_query = filename_to_be_updated_gold.replace('\n', f"', \n" + "\t"*8 + "'")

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
                    season_name,
                    detail_id,
                    detail_id_description,
                    period_id,
                    period,
                    matchday,
                    team_opid,
                    team_id,
                    team_name,
                    opponent_opid,
                    opponent_id,
                    opponent_name,
                    home_team_opid,
                    home_team_id,
                    home_team_name,
                    away_team_opid,
                    away_team_id,
                    away_team_name,
                    side,
                    score,
                    score_opponent,
                    last_modified
                FROM opta.ma1_detailed_fixtures_and_results
                WHERE
                    game_id in (
                                '{last_matches_query}'
                                );
            """

query_execution_df = from_query_to_df(sql_query_from_MA1, DATABASE, OUTPUT_LOCATION) 
print_and_display(query_execution_df, should_print=False)

objects = []
last_files = []
paginator = S3_CLIENT.get_paginator('list_objects_v2')
page_iterator = paginator.paginate(Bucket=DESTINATION_BUCKET_RAW_NAME, Prefix=f"{prefix_aws}MA2_stats_logs/{formatted_today}/")

for page in page_iterator:
    contents = page['Contents']
    objects.extend(contents)

for index,obj in enumerate(objects):
    # if 'xml' in obj['Key'] and obj['Key'].split('-')[-2] in last_matches:
    #     last_files.append(obj['Key'])
    
    if 'xml' in obj['Key']:
        last_files.append(obj['Key'])

matchinfo_columns = ['id']
contestants_columns = ['id']
contestant_suffixes= ['_home','_away']
matchdetails_columns = ['matchLengthMin', 'matchLengthSec']
periods_columns = ['start', 'end', 'lengthMin', 'lengthSec', 'announcedInjuryTime']
lineUp_columns = ['formationUsed']
teamOfficial_columns = ['shortFirstName', 'shortLastName']

feed_text_list = []
for conta_files, key in enumerate(last_files):
    filename = key.replace(".xml", ".parquet")
    # filename = key.replace(".xml", ".parquet")
    put_log_in_events(LOGGROUPNAME, logStreamName, f"[{round((conta_files+1)/len(last_files)*100, 2)}%] [{conta_files+1}/{len(last_files)}], Item = {filename}")
    source = {'Bucket': DESTINATION_BUCKET_RAW_NAME, 'Key': key}
    object = S3_CLIENT.get_object(**source)
    feed_text_list.append(object['Body'].read().decode('utf-8'))

feed_text = '\n'.join(feed_text_list)
feed_text = feed_text.replace('\n<matchesStats>','').replace('\n</matchesStats>','') + '\n</matchesStats>'
# feed_text.replace('<matchesStats>', '').replace('</matchesStats>', '')
tree = ET.ElementTree(ET.fromstring(feed_text))

if '<matchStats>' in feed_text:
    root = tree.getroot()

    support = []
    contamatch = 0

    for feed in root:
        for index, child in enumerate(feed):
            if child.tag == 'matchInfo':
                extract_attribute_function(element=child, column_list=matchinfo_columns, support=support, contamatch=contamatch, append=True, text=False)

                for lev1 in child:
                    if lev1.tag == 'contestants':
                        for index, lev2 in enumerate(lev1):
                            position = lev2.get("position")
                            if position is not None:
                                contestant_suffixes[index] = f'_{position}'
                            extract_attribute_function(element=lev2, column_list=contestants_columns, support=support, contamatch=contamatch, suffix=contestant_suffixes[index], append=False, text=False)

            if child.tag == 'liveData':
                for lev1 in child:
                    if lev1.tag == 'matchDetails':
                        extract_attribute_function(element=lev1, column_list=matchdetails_columns, support=support, contamatch=contamatch, append=False, text=False)

                        for lev2 in lev1:
                            if lev2.tag == 'periods':
                                for lev3 in lev2:
                                    suffixes_id_periods = f"_{lev3.get('id')}"
                                    extract_attribute_function(element=lev3, column_list=periods_columns, support=support, contamatch=contamatch, suffix=suffixes_id_periods, append=False, text=False)
            
                    if lev1.tag == 'lineUp':
                        id_cont = lev1.get("contestantId")
                        sub_key = 'contestant_id_'
                        prefix = [f'_{key[len(sub_key):]}' for key, val in support[contamatch].items() if key.startswith(sub_key) and val == id_cont][0]
                        extract_attribute_function(element=lev1, column_list=lineUp_columns, support=support, contamatch=contamatch, suffix=prefix, append=False, text=False)

                        for lev2 in lev1:
                            if lev2.tag == 'teamOfficial':
                                extract_attribute_function(element=lev2, column_list=teamOfficial_columns, support=support, contamatch=contamatch, suffix=prefix, append=False, text=False)
                            
                            if lev2.tag == 'teamStats':
                                for lev3 in lev2:
                                    extract_attribute_function(element=lev3, column_list=[], support=support, contamatch=contamatch, suffix=f"_{lev3.get('type')}{prefix}", append=False, text=True)
       
        contamatch +=1

MA2_teams_stats_df = pd.DataFrame(support)

m2 = pd.melt(MA2_teams_stats_df, id_vars=[i for i in MA2_teams_stats_df.columns if ('_home' not in i and '_away' not in i) or 'lineUp_formationUsed' in i], var_name='Variable', value_name='Value')

m2['side'] = m2['Variable'].str.split('_').str[-1].replace('home', 'Home').replace('away', 'Away')
m2['Variable'] = m2.apply(lambda row: row['Variable'].replace(f"_{row['side']}".lower(), ''), axis=1)
m2_pivot = m2.pivot(index=[i for i in m2.columns if i not in ['Variable', 'Value']], columns='Variable', values='Value').reset_index()
m2_pivot.columns.name = None

for i in ['period_start_1','period_start_2','period_start_3','period_start_4','period_end_1','period_end_2','period_end_3','period_end_4','matchInfo_lastUpdated']:
    if i in m2_pivot.columns:    
        if i in ['period_start_1','period_start_2','period_end_1','period_end_2']:
            m2_pivot[i] = pd.to_datetime(m2_pivot[i], format = '%Y-%m-%d %H:%M:%S')
        else:
            m2_pivot[i] = pd.to_datetime(m2_pivot[i], format = '%Y-%m-%dT%H:%M:%SZ')

meg = m2_pivot.merge(query_execution_df, left_on=['matchInfo_id', 'side'], right_on=['game_id', 'side'])

columns_to_check = ['game_opid', 'game_id', 'game_date','competition_opid', 'competition_id', 'competition_name', 'season_opid', 'season_id',
                                            'season_name', 'matchday', 'match_type', 'period_id', 'period', 'team_opid', 'team_id', 'team_name', 
                                            'opponent_opid', 'opponent_id', 'opponent_name','score','score_opponent', 'result', 
                                            'side', 'penaltyscore','penaltyscore_opponent',
                                            'round_number', 'round_name', 'round_pool','FirstLegId',
                                            'venue_id', 'venue_city',
                                            'home_team_opid', 'home_team_id', 'home_team_name', 'away_team_opid', 'away_team_id', 'away_team_name', 
                                            'teamofficial_shortfirstname', 'teamOfficial_shortFirstName', 'teamOfficial_shortLastName', 'last_modified', 'detail_id', 'detail_id_description', 'game_system_id']

missing_columns = [col for col in columns_to_check if col not in meg.columns]
present_columns = [col for col in columns_to_check if col in meg.columns]

final = meg[present_columns + [col for col in meg.columns if col not in present_columns]]

for col in final.columns:
    try:
        if not pd.api.types.is_datetime64_any_dtype(final[col]) and col not in ['lineUp_formationUsed_home', 'lineUp_formationUsed_away', 'season_name', 'stat_text_formationUsed']:
            final[col] = final[col].astype(float)
        #print(col,  ' ', f1[col].dtype)
    except ValueError:
        pass  # Handle any specific columns that might raise an error

float_columns = final.select_dtypes(include=[float]).columns
final[float_columns] = final[float_columns].fillna(0.0)

final = final.drop(columns=['matchInfo_id', 'contestant_id'])

for i in range(0, len(final), 2):
    sub_df = final.iloc[i:i+2].copy()
    sopid = str(int(float(sub_df['season_opid'].iloc[0])))
    copid = str(int(float(sub_df['competition_opid'].iloc[0])))
    filename = f"{prefix_aws}teams/{sopid}/srml-{copid}-{sopid}-{sub_df['game_opid'].iloc[0]}-{sub_df['game_id'].iloc[0]}-{name_aws}.parquet"
    put_log_in_events(LOGGROUPNAME, logStreamName, f"[{round((i+2)/len(final)*100, 2)}%] [{i+2}/{len(final)}], Item = {filename}")
    S3_RESOURCE.Bucket(DESTINATION_BUCKET_GOLD_NAME).put_object(Key=filename,Body=sub_df.to_parquet())