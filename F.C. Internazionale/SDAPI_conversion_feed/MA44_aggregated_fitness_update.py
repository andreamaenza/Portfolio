from utilities.SDAPI_useful_functions import *
from datetime import timedelta

logStreamName = "MA44_stats-update_logs"

put_log_in_events(LOGGROUPNAME, logStreamName, "Inizio esecuzione job")

today = datetime.now()
formatted_today = today.strftime('%Y%m%d')

name_aws = 'aggregated-fitness'
prefix_aws = f'SDAPI/MA44_{name_aws}/'
# to_be_updated_file_location = f'SDAPI/MAR_match_reference/matches_log/to_be_updated_matches_{formatted_today}.txt'

# sql_query_from_MA1 = f"""
#                 SELECT
#                     ma1.game_opid,
#                     ma1.game_id,
#                     ma1.game_date,
#                     ma1.competition_opid,
#                     ma1.competition_id,
#                     ma1.competition_name,
#                     ma1.season_opid,
#                     ma1.season_id,
#                     ma1.season_name,
#                     ma1.detail_id,
#                     ma1.detail_id_description,
#                     ma1.period_id,
#                     ma1.period,
#                     ma1.matchday,
#                     ma1.team_opid,
#                     ma1.team_id,
#                     ma1.team_name,
#                     ma1.opponent_opid,
#                     ma1.opponent_id,
#                     ma1.opponent_name,
#                     ma1.side,
#                     ma1.score,
#                     ma1.score_opponent,
#                     ma1.last_modified
#                 FROM opta.ma1_detailed_fixtures_and_results ma1
#                 JOIN (
#                     SELECT DISTINCT game_id
#                     FROM opta.mar_match_reference
#                     WHERE update_date = (
#                             SELECT MAX(update_date)
#                             FROM opta.mar_match_reference
#                         )
#                 ) mar ON ma1.game_id = mar.game_id
#                 WHERE
#                     competition_opid in (5,8,9,21,22,23,24,99,363,724) and
#                     season_opid in (2022, 2023);
#             """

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
                    side,
                    score,
                    score_opponent,
                    last_modified
                FROM opta.ma1_detailed_fixtures_and_results
                WHERE
                    competition_opid in (5,8,9,21,22,23,24,99,363,724) and
                    season_opid in (2022, 2023);
            """

query_execution_df = from_query_to_df(sql_query_from_MA1, DATABASE, OUTPUT_LOCATION) 
print_and_display(query_execution_df, should_print=False)

objects = []
last_files = []
paginator = S3_CLIENT.get_paginator('list_objects_v2')
page_iterator = paginator.paginate(Bucket=DESTINATION_BUCKET_RAW_NAME, Prefix=f"{prefix_aws}fifa")
# f"{prefix_aws}2019/"

for page in page_iterator:
    contents = page['Contents']
    objects.extend(contents)

for index,obj in enumerate(objects):
    if 'xml' in obj['Key']:
        last_files.append(obj['Key'])

last_files = [j for i in list(query_execution_df['game_id'].unique()) for j in last_files if i in j]

def modify_and_invert_dict_keys(row, inverted = False):
    modified_dictionary = {}
    for key, value in row.items():
        if key.endswith('_home'):
            if not inverted:
                new_key = key[:-5]
            else:
                new_key = key[:-4] + 'opponent'
        elif key.endswith('_away'):
            if not inverted:
                new_key = key[:-4] + 'opponent'
            else:
                new_key = key[:-5]
        else:
            new_key = key
        
        modified_dictionary[new_key] = value
    
    if not inverted:
        modified_dictionary['side'] = 'Home'
    else:
        modified_dictionary['side'] = 'Away'
    
    return modified_dictionary

def to_float_and_fillna(sub_df):
    sub_df = sub_df.dropna(axis=1, how='all').copy()

    for col in sub_df.columns:
        try:
            if not pd.api.types.is_datetime64_any_dtype(sub_df[col]) and col not in ['game_opid', 'team_opid', 'opponent_opid', 'lineUp_formationUsed', 'lineUp_formationUsed_opponent', 'season_name', 'stat_formationUsed', 'stat_formationUsed_opponent']:
                sub_df[col] = sub_df[col].astype(float)
            #print(col,  ' ', f1[col].dtype)
        except ValueError:
            pass  # Handle any specific columns that might raise an error
    
    float_columns = sub_df.select_dtypes(include=[float]).columns
    sub_df[float_columns] = sub_df[float_columns].fillna(0.0)
    return sub_df

matchinfo_columns = ['id']
contestants_columns = ['id']
contestant_suffixes= ['_home','_away']
player_columns = ['playerId']
fitnessStats_columns = ['id', 'name', 'unit', 'lowerThreshold', 'upperThreshold', 'thresholdUnit', 'timeThresholdMilliseconds']

conta_files = 0

for last_files_block in ottieni_blocchi(last_files, dimensione_blocco=1):
    feed_text_list = []
    for key in last_files_block:
        put_log_in_events(LOGGROUPNAME, logStreamName, f"[{round((conta_files)/len(last_files)*100, 2)}%] [{conta_files}/{len(last_files)}], Item = {key}")
        source = {'Bucket': DESTINATION_BUCKET_RAW_NAME, 'Key': key}
        object = S3_CLIENT.get_object(**source)
        feed_text_list.append(object['Body'].read().decode('utf-8'))
        conta_files += 1
    
    feed_text = '\n'.join(feed_text_list)
    tree = ET.ElementTree(ET.fromstring(feed_text))
    
    if '<remoteAggregatedFitness>' in feed_text:
        root = tree.getroot()
    
        support = []
        appo_players = []
        support_players = []
        contamatch = 0
        contaplayers = 0
        contamatch_players = 0
    
        for index, child in enumerate(root):
            if child.tag == 'matchInfo':
                extract_attribute_function(element=child, column_list=matchinfo_columns, support=support, contamatch=contamatch, append=True, text=False)
                extract_attribute_function(element=child, column_list=matchinfo_columns, support=appo_players, contamatch=contamatch_players, append=True, text=False)

                for lev1 in child:
                    if lev1.tag == 'contestants':
                        for index, lev2 in enumerate(lev1):
                            position = lev2.get("position")
                            if position is not None:
                                contestant_suffixes[index] = f'_{position}'
                            extract_attribute_function(element=lev2, column_list=contestants_columns, support=support, contamatch=contamatch, suffix=contestant_suffixes[index], append=False, text=False)
                            extract_attribute_function(element=lev2, column_list=contestants_columns, support=appo_players, contamatch=contamatch_players, suffix=contestant_suffixes[index], append=False, text=False)

            if child.tag == 'liveData':
                for lev1 in child:
                    if lev1.tag == 'fitnessStats':
                        for lev2 in lev1:
                            extract_attribute_function(element=lev2, column_list=fitnessStats_columns, support=support, contamatch=contamatch, add_in_list=True, append=False, text=False)

                    if lev1.tag == 'lineUp':
                        id_cont = lev1.get("contestantId")
                        sub_key = 'contestant_id_'
                        prefix = [f'_{key[len(sub_key):]}' for key, val in support[contamatch].items() if key.startswith(sub_key) and val == id_cont][0]
                        for lev2 in lev1:
                            if lev2.tag == 'player':
                                support_players.append(appo_players[contamatch_players])
                                new_side = prefix.strip('_')
                                support_players[contaplayers]['side'] = new_side[0].upper() + new_side[1:]
                                extract_attribute_function(element=lev2, column_list=player_columns, support=support_players, contamatch=contaplayers, append=False, text=False)
                                for lev3 in lev2:
                                    for lev4 in lev3:
                                        sf = f"_{lev3.tag.replace('fitnessDataAggregates','')}_{support[0]['statType_name'][support[0]['statType_id'].index(lev4.get('typeId'))]}".lower().replace(' ', '_')
                                        extract_attribute_function(element=lev4, column_list=[], support=support_players, contamatch=contaplayers, suffix=sf, append=False, text=True)
                                contaplayers +=1

                            if lev2.tag == 'teamStats':
                                for lev3 in lev2:
                                    for lev4 in lev3:
                                        sf = f"_{lev3.tag.replace('fitnessDataAggregates','')}_{support[0]['statType_name'][support[0]['statType_id'].index(lev4.get('typeId'))]}{prefix}".lower().replace(' ', '_')
                                        extract_attribute_function(element=lev4, column_list=[], support=support, contamatch=contamatch, suffix=sf, append=False, text=True)
        
        row_to_be_modified = support[contamatch].copy()
        support[contamatch] = modify_and_invert_dict_keys(row_to_be_modified)
        support.append(modify_and_invert_dict_keys(row_to_be_modified, inverted=True))
        contamatch+=2
        contamatch_players+=1

    MA2_teams_stats_df = pd.DataFrame(support)
    MA2_players_stats_df = pd.DataFrame(support_players)
    
    for df_index, ma2_df in enumerate([MA2_teams_stats_df, MA2_players_stats_df]):
        if not ma2_df.empty:
            meg = query_execution_df.merge(ma2_df, left_on=['game_id', 'side'], right_on=['matchInfo_id', 'side'])
    
            for i in ['game_date','period_start_1','period_start_2','period_start_3','period_start_4','period_end_1','period_end_2','period_end_3','period_end_4','last_modified']:
                if i in meg.columns:    
                    if i in ['game_date', 'period_start_1','period_start_2','period_end_1','period_end_2','last_modified']:
                        meg[i] = pd.to_datetime(meg[i], format = '%Y-%m-%d %H:%M:%S')
                    else:
                        meg[i] = pd.to_datetime(meg[i], format = '%Y-%m-%dT%H:%M:%SZ')    
            
            
            columns_to_check = ['game_opid', 'game_id', 'game_date', 'player_playerId', 'player_shortFirstName',         'player_shortLastName', 'player_knownName', 'player_matchName', 'player_shirtNumber', 'player_position',     'player_subPosition', 'player_positionSide', 'player_formationPlace',
                                'competition_opid', 'competition_id', 'competition_name', 'season_opid', 'season_id',
                                'season_name', 'period_id', 'period', 'matchday', 'team_opid', 'team_id', 'team_name', 
                                'opponent_opid', 'opponent_id', 'opponent_name','score','score_opponent', 
                                'side', 'lineUp_formationUsed', 'lineUp_formationUsed_opponent',
                                'teamOfficial_id', 'teamOfficial_shortFirstName', 'teamOfficial_type', 'teamOfficial_shortLastName',
                                'teamOfficial_id_opponent', 'teamOfficial_shortFirstName_opponent', 'teamOfficial_type_opponent', 'teamOfficial_shortLastName_opponent',
                                'kit_id', 'kit_colour1', 'kit_colour2', 'kit_type', 'kit_id_opponent', 'kit_colour1_opponent', 'kit_colour2_opponent', 'kit_type_opponent',
                                'last_modified', 'detail_id', 'detail_id_description']
            
            missing_columns = [col for col in columns_to_check if col not in meg.columns]
            present_columns = [col for col in columns_to_check if col in meg.columns]
            
            final = meg[present_columns + [col for col in meg.columns if col not in present_columns]]
    
            
            if df_index == 0:
                final_teams = final.drop(columns=['matchInfo_id', 'contestant_id', 'contestant_id_opponent'])
                final_teams.rename(columns={col: col.replace('stat_text_', 'stat_') for col in final_teams.columns if col.startswith('stat_text_')}, inplace=True)
                rome_timezone = pytz.timezone('Europe/Rome')
                final_teams['glue_date'] = datetime.now(rome_timezone)+ timedelta(hours=1)
                final_teams['code_version'] = '2024-04-09 v1'
                for i in range(0, len(final_teams), 2):
                    sub_df_teams = final_teams.iloc[i:i+2].copy()
    
                    sub_df_teams_to_write = to_float_and_fillna(sub_df_teams)
                    
                    sopid = str(int(float(sub_df_teams_to_write['season_opid'].iloc[0])))
                    copid = str(int(float(sub_df_teams_to_write['competition_opid'].iloc[0])))
                    filename = f"{prefix_aws}teams/{sopid}/srml-{copid}-{sopid}-{sub_df_teams_to_write['game_opid'].iloc[0]}-{sub_df_teams_to_write['game_id'].iloc[0]}-teams-{name_aws}.parquet"
                    log_string = f"[{round(((conta_files-1)+(i+2)/(len(final)))/len(last_files)*100,2)}%] [{conta_files}/{len(last_files)}] [{i+2}/{len(final)}], Item = {filename}"
                    put_log_in_events(LOGGROUPNAME, logStreamName, log_string)
                    S3_RESOURCE.Bucket(DESTINATION_BUCKET_GOLD_NAME).put_object(Key=filename,Body=sub_df_teams_to_write.to_parquet())
                    print_and_display(sub_df_teams_to_write, should_print=False)
            else:
                final_players = final.drop(columns='matchInfo_id').sort_values(by='game_id').reset_index(drop=True)
    
                colonne = list(final_players.columns).copy()
                
                final_players_minute_per_player = final_players.copy()
                
                final_players_minute_per_player.rename(columns={'player_playerId':'player_id'}, inplace=True)
                rome_timezone = pytz.timezone('Europe/Rome')
                final_players_minute_per_player['glue_date'] = datetime.now(rome_timezone)+ timedelta(hours=1)
                final_players_minute_per_player['code_version'] = '2024-04-09 v1'

                reordered_columns = ([i for i in final_players_minute_per_player.columns if 'stat_text_' not in i] +
                    [i for i in final_players_minute_per_player.columns if 'stat_text_' in i])
                final_players_minute_per_player = final_players_minute_per_player[reordered_columns]
                final_players_minute_per_player.rename(columns={col: col.replace('stat_text_', 'stat_') for col in final_players_minute_per_player.columns if col.startswith('stat_text_')}, inplace=True)
    
                gruppato = list(final_players_minute_per_player.groupby('game_id')['player_id'].count().reset_index(drop=True))
                contat = 0
                for i in range(0, len(gruppato)):
                    sub_df_players = final_players_minute_per_player[contat:(contat+gruppato[i])].copy()
                    sub_df_players_to_write = to_float_and_fillna(sub_df_players)
                    contat+=gruppato[i]
    
                    sopid = str(int(float(sub_df_players_to_write['season_opid'].iloc[0])))
                    copid = str(int(float(sub_df_players_to_write['competition_opid'].iloc[0])))
                    filename = f"{prefix_aws}players/{sopid}/srml-{copid}-{sopid}-{sub_df_players_to_write['game_opid'].iloc[0]}-{sub_df_players_to_write['game_id'].iloc[0]}-players-{name_aws}.parquet"
                    S3_RESOURCE.Bucket(DESTINATION_BUCKET_GOLD_NAME).put_object(Key=filename,Body=sub_df_players_to_write.to_parquet())
                    print_and_display(sub_df_players_to_write, should_print=False)
put_log_in_events(LOGGROUPNAME, logStreamName, "Fine esecuzione job")