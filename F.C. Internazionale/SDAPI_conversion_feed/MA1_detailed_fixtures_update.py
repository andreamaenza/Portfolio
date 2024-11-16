from utilities.SDAPI_useful_functions import *
from datetime import timedelta

logStreamName = "MA1-gold-ingestion_logs"

put_log_in_events(LOGGROUPNAME, logStreamName, "Inizio esecuzione job")

name_aws = 'fixtures'
prefix = f'SDAPI/MA1_{name_aws}/'
to_be_updated_file_location = 'SDAPI/MA1_filename_to_be_updated_gold.txt'

sql_query = """
                SELECT
                    tournamentcalendar_id,
                    tournamentCalendar_season_opId,
                    COALESCE(competition_opId, -1) AS competition_opId
                FROM opta.ma0_competition
                ORDER BY tournamentCalendar_season_opId, competition_opId;
            """

sql_query_mapping = f"""
                SELECT
                    sdapi_id,
                    opta_id,
                    entity_type
                FROM opta.mappings
                WHERE entity_type in ('contestant', 'fixture');
            """

query_execution_df = from_query_to_df(sql_query, DATABASE, OUTPUT_LOCATION)
query_mapping_df = from_query_to_df(sql_query_mapping, DATABASE, OUTPUT_LOCATION)

# ---- da girare se voglio aggiornare tutti i file del raw ----------------
# COMMENTARE RIGHE DA 71 A 74 e 423, 424
# objects = []
# last_files = []
# paginator = S3_CLIENT.get_paginator('list_objects_v2')
# page_iterator = paginator.paginate(Bucket=DESTINATION_BUCKET_RAW_NAME, Prefix=prefix)

# for page in page_iterator:
#     contents = page['Contents']
#     objects.extend(contents)

# for index,obj in enumerate(objects):
#     if 'xml' in obj['Key']:
#         last_files.append(obj['Key'])

response_filename = S3_CLIENT.get_object(Bucket=DESTINATION_BUCKET_RAW_NAME, Key = to_be_updated_file_location)
filename_to_be_updated_gold = response_filename['Body'].read().decode('utf-8')
last_files = filename_to_be_updated_gold.strip('\n').split('\n')
decremental_last_files = last_files.copy()

matchinfo_columns = ['id', 'coverageLevel', 'date', 'time', 'week', 'lastUpdated']
competition_columns = ['id', 'name', 'competitionCode']
tournamentcalendar_columns = ['id']
matchdetails_columns = ['periodId', 'matchStatus', 'winner', 'relatedMatchId']
venue_columns = ['id', 'longName']
stage_columns = []
scores_columns = ['home', 'away']
contestants_columns = ['id', 'name']
contestant_suffixes= ['_home','_away']
series_columns = ['id']
matchOfficials = ['id', 'firstName','lastName']

period = {
        '1': 'First half',
        '2': 'Second half',
        '3': 'Extra time - first half',
        '4': 'Extra time - second half',
        '5': 'Penalty shootout',
        '10': 'Half time',
        '11': 'End of second half - before extra time',
        '12': 'Extra time - half time',
        '13': 'End of extra time - before penalties',
        '14': 'Full time',
        '16': 'Pre-match'
    }

coverage_level = {
        '1': "Post-match result of the match",
        '2': "Post-match result of the match and goal scorers",
        '3': "Post-match result of the match and goal scorers, line-ups and basic events",
        '4': "Live scores",
        '5': "Live scores and goal scorers",
        '6': "Live scores and Post-match",
        '7': "Live scores with goal scorers and Post-match",
        '8': "Live scores, goal scorers, line-ups, bookings, substitutions and stats",
        '9': "Tier 8 + formations, assists, and penalty shootout scorers",
        '10': "Tier 8 + 9 + 12",
        '11': "Live basic performance data",
        '12': "Performance data collected post-match",
        '13': "Live performance data",
        '14': "Tier 12 + Post-match Pro",
        '15': "Tier 13 + Post-match Pro"
    }

for conta_files, key in enumerate(last_files):
    filename = key.replace(".xml", ".parquet")
    put_log_in_events(LOGGROUPNAME, logStreamName, f"[{round((conta_files+1)/len(last_files)*100, 2)}%] [{conta_files+1}/{len(last_files)}], Item = {filename}")
    source = {'Bucket': DESTINATION_BUCKET_RAW_NAME, 'Key': key}
    object = S3_CLIENT.get_object(**source)
    feed_text = object['Body'].read().decode('utf-8')
    tree = ET.ElementTree(ET.fromstring(feed_text))
    
    if '<match>' in feed_text:
        feed = tree.getroot()

        #---------------------------------------------------------------------

        support = []
        contamatch = 0
        for child in feed:
            for index, lev1 in enumerate(child):
                if lev1.tag == 'matchInfo':
                    extract_attribute_function(element=lev1, column_list=matchinfo_columns, support=support, contamatch=contamatch, append=True, text=False)
                    if 'matchInfo_coverageLevel' in support[contamatch]:
                        if support[contamatch]['matchInfo_coverageLevel'] is not None:
                            support[contamatch]['matchInfo_coverageLevel_description'] = coverage_level[support[contamatch]['matchInfo_coverageLevel']]
                    
                    if 'matchInfo_date' in support[contamatch]:
                        if support[contamatch]['matchInfo_date'] is not None:
                            support[contamatch]['matchInfo_date'] = support[contamatch]['matchInfo_date'].strip('Z') + 'T' + support[contamatch]['matchInfo_time']
                            support[contamatch]['tbc'], support[contamatch]['matchInfo_date'] = convert_to_rome_time(support[contamatch]['matchInfo_date'])
                            support[contamatch]['matchInfo_lastUpdated'] = convert_to_rome_time(support[contamatch]['matchInfo_lastUpdated'])[1]

                    for lev2 in lev1:
                        if lev2.tag == 'competition':
                            extract_attribute_function(element=lev2, column_list=competition_columns, support=support, contamatch=contamatch, append=False, text=False)
                        
                        if lev2.tag == 'tournamentCalendar':
                            extract_attribute_function(element=lev2, column_list=tournamentcalendar_columns, support=support, contamatch=contamatch, append=False, text=True)
                        
                        if lev2.tag == 'venue':
                            extract_attribute_function(element=lev2, column_list=venue_columns, support=support, contamatch=contamatch, append=False, text=False)
                        
                        if lev2.tag == 'stage':
                            extract_attribute_function(element=lev2, column_list=stage_columns, support=support, contamatch=contamatch, append=False, text=True)
                        
                        if lev2.tag == 'series':
                            extract_attribute_function(element=lev2, column_list=series_columns, support=support, contamatch=contamatch, append=False, text=True)
                        
                        if lev2.tag == 'contestants':
                            for index, lev3 in enumerate(lev2):
                                position = lev3.get("position")
                                if position is not None:
                                    contestant_suffixes[index] = f'_{position}'
                                extract_attribute_function(element=lev3, column_list=contestants_columns, support=support, contamatch=contamatch, suffix=contestant_suffixes[index], append=False, text=False)
                
                elif lev1.tag == 'liveData':
                    for lev2 in lev1:
                        if lev2.tag == 'matchDetails':
                            extract_attribute_function(element=lev2, column_list=matchdetails_columns, support=support, contamatch=contamatch, append=False, text=False)

                            if 'matchDetails_periodId' in support[contamatch]:
                                if support[contamatch]['matchDetails_periodId'] is not None:
                                    support[contamatch]['matchDetails_period'] = period[support[contamatch]['matchDetails_periodId']]
                        
                            for lev3 in lev2:
                                if lev3.tag == 'scores':
                                    for lev4 in lev3:
                                        if lev4.tag != 'aggregate':
                                            extract_attribute_function(element=lev4, column_list=scores_columns, support=support, contamatch=contamatch, append=False, text=False)

                        if lev2.tag == 'matchDetailsExtra':
                            for lev3 in lev2:
                                if lev3.tag == 'matchOfficials':
                                    for lev4 in lev3:
                                        extract_attribute_function(element=lev4, column_list=matchOfficials, support=support, contamatch=contamatch, attribute_as_suffix='type', append=False, text=False)
                                        name = ''
                                        surname = ''
                                        matches_first = [key for key in support[contamatch].keys() if key.startswith('matchOfficial_firstName')]
                                        matches_last = [key for key in support[contamatch].keys() if key.startswith('matchOfficial_lastName')]
                                        if matches_first:
                                            if support[contamatch][matches_first[0]] is not None:
                                                name = support[contamatch][matches_first[0]]
                                        
                                        if matches_last:
                                            if support[contamatch][matches_last[0]] is not None:
                                                surname = support[contamatch][matches_last[0]]

                                        support[contamatch]['matchOfficial_CompleteName'] = name + ' ' + surname
                            
            contamatch +=1

        f1 = pd.DataFrame(support)

        f1 = pd.merge(f1, query_execution_df, left_on='tournamentCalendar_id', right_on='tournamentcalendar_id', how='left')
        del f1['tournamentcalendar_id']
        contestant_info_list = list(set(list(f1['contestant_id_away']) + list(f1['contestant_id_home'])))
        filtered_list_contestant_info_list = [value for value in contestant_info_list if value is not np.nan]

        filtered_list_contestant_info_list_df = pd.DataFrame({'sdapi_id': filtered_list_contestant_info_list})
        filtered_list_contestant_info_list_mapping_df = filtered_list_contestant_info_list_df.merge(query_mapping_df[query_mapping_df['entity_type'] == 'contestant'][['sdapi_id', 'opta_id']], on = 'sdapi_id', how='left')

        yet_mapped_df = filtered_list_contestant_info_list_mapping_df[~filtered_list_contestant_info_list_mapping_df['opta_id'].isnull()].copy().reset_index(drop=True)
        to_be_mapped_df = filtered_list_contestant_info_list_mapping_df[filtered_list_contestant_info_list_mapping_df['opta_id'].isnull()].copy().reset_index(drop=True)

        mapped_df = mappings_function(list(to_be_mapped_df['sdapi_id']), 'Mappings_contestant')

        yet_mapped_df['suppliers_name'] = 'OPTA'
        yet_mapped_df['suppliers_entityId'] = yet_mapped_df['opta_id'].str[1:]
        yet_mapped_df.rename(columns = {'opta_id':'suppliers_entityId_contestants', 'sdapi_id':'mapping_uuid'}, inplace = True)
        yet_mapped_df = yet_mapped_df[['suppliers_name','suppliers_entityId','suppliers_entityId_contestants','mapping_uuid']].reset_index(drop=True)

        mapping_contestant_df_composed = pd.concat([mapped_df, yet_mapped_df], axis = 0).reset_index(drop=True)
        mapping_contestant_df_composed.rename(columns = {'mapping_uuid':'contestant_id'}, inplace=True)
        match_info_list = list(f1['matchInfo_id'].unique())

        filtered_list_match_info_list = [value for value in match_info_list if value is not np.nan]

        filtered_list_match_info_list_df = pd.DataFrame({'sdapi_id': filtered_list_match_info_list})
        filtered_list_match_info_list_mapping_df = filtered_list_match_info_list_df.merge(query_mapping_df[query_mapping_df['entity_type'] == 'fixture'][['sdapi_id', 'opta_id']], on = 'sdapi_id', how='left')

        yet_mapped_match_df = filtered_list_match_info_list_mapping_df[~filtered_list_match_info_list_mapping_df['opta_id'].isnull()].copy().reset_index(drop=True)
        to_be_mapped_match_df = filtered_list_match_info_list_mapping_df[filtered_list_match_info_list_mapping_df['opta_id'].isnull()].copy().reset_index(drop=True)

        mapped_match_df = mappings_function(list(to_be_mapped_match_df['sdapi_id']), 'Mappings_fixture')

        yet_mapped_match_df['suppliers_name'] = 'OPTA'
        yet_mapped_match_df['suppliers_entityId'] = yet_mapped_match_df['opta_id'].str[1:]
        yet_mapped_match_df.rename(columns = {'opta_id':'suppliers_entityId_games', 'sdapi_id':'mapping_uuid'}, inplace = True)
        yet_mapped_match_df = yet_mapped_match_df[['suppliers_name','suppliers_entityId','suppliers_entityId_games','mapping_uuid']].reset_index(drop=True)

        mapping_match_df_composed = pd.concat([mapped_match_df, yet_mapped_match_df], axis = 0).reset_index(drop=True)
        mapping_match_df_composed.rename(columns = {'mapping_uuid':'matchInfo_id'}, inplace=True)

        f1 = pd.merge(f1, mapping_match_df_composed[['matchInfo_id', 'suppliers_entityId_games']], on= 'matchInfo_id', how='left')

        mapping_contestant_df_composed_home = mapping_contestant_df_composed[['contestant_id', 'suppliers_entityId_contestants']].copy()
        mapping_contestant_df_composed_home.rename(columns={'contestant_id':'contestant_id_home', 'suppliers_entityId_contestants':'suppliers_entityId_contestants_home'}, inplace=True)
        f1 = pd.merge(f1, mapping_contestant_df_composed_home[['contestant_id_home', 'suppliers_entityId_contestants_home']], on= 'contestant_id_home', how='left')

        mapping_contestant_df_composed_away = mapping_contestant_df_composed[['contestant_id', 'suppliers_entityId_contestants']].copy()
        mapping_contestant_df_composed_away.rename(columns={'contestant_id':'contestant_id_away', 'suppliers_entityId_contestants':'suppliers_entityId_contestants_away'}, inplace=True)
        f1 = pd.merge(f1, mapping_contestant_df_composed_away[['contestant_id_away', 'suppliers_entityId_contestants_away']], on='contestant_id_away', how='left')
        f1.rename(columns={
                        'matchInfo_id': 'game_id',
                        'suppliers_entityId_games': 'game_opId',
                        'matchDetails_periodId': 'period_id',
                        'matchDetails_period': 'Period',
                        'matchDetails_matchStatus': 'Type',
                        'matchDetails_winner': 'MatchWinner',
                        'matchDetails_relatedMatchId': 'FirstLegId',
                        'ht_home': 'HalfscoreHome',
                        'total_home': 'ScoreHome',
                        'ht_away': 'HalfscoreAway',
                        'ft_home': 'NinetyScoreHome',
                        'ft_away': 'NinetyScoreAway',
                        'et_home': 'ExtraScoreHome',
                        'et_away': 'ExtraScoreAway',
                        'pen_home': 'PenaltyScoreHome',
                        'pen_away': 'PenaltyScoreAway',
                        'total_away': 'ScoreAway',
                        'contestant_id_away': 'away_team_id',
                        'contestant_id_home': 'home_team_id',
                        'suppliers_entityId_contestants_home': 'home_team_opId',
                        'suppliers_entityId_contestants_away': 'away_team_opId',
                        'suppliers_entityId_contestants_home2': 'team_opId',
                        'suppliers_entityId_contestants_away2': 'opponent_opId',
                        'contestant_name_away': 'away_team_name',
                        'contestant_name_home': 'home_team_name',
                        'competition_competitionCode': 'competition_code',
                        'competition_id': 'competition_id',
                        'competition_name': 'competition_name',
                        'tournamentCalendar_id': 'season_id',
                        'tournamentCalendar_season_opId': 'season_opId',
                        'tournamentCalendar_text': 'season_name',
                        'matchInfo_coverageLevel': 'detail_id',
                        'matchInfo_coverageLevel_description': 'detail_id_description',
                        'matchInfo_lastUpdated': 'last_modified',
                        'matchInfo_week': 'MatchDay',
                        'matchInfo_date': 'game_date',
                        'matchOfficial_CompleteName_Fourth official': 'Fourth official',
                        'matchOfficial_CompleteName_Lineman 1': 'Lineman#1',
                        'matchOfficial_CompleteName_Lineman 2': 'Lineman#2',
                        'matchOfficial_CompleteName_Main': 'Referee',
                        'matchOfficial_id_Fourth official': 'Fourth official uID',
                        'matchOfficial_id_Lineman 1': 'Lineman#1 uID',
                        'matchOfficial_id_Lineman 2': 'Lineman#2 uID',
                        'matchOfficial_id_Main': 'Referee uID',
                        'venue_city': 'venue_city',
                        'series_series_text': 'round_pool',
                        'stage_stage_text': 'stage_type'
                    }, inplace=True)
        
        def transform_side(df, side):
            transformed_df = df.copy()
            opponent_side = 'Away' if side == 'Home' else 'Home'
            
            col1 = ['score','ninetyscore','extrascore','penaltyscore','team_id',
                    'team_opId','team_name','score_opponent','ninetyscore_opponent',
                    'extrascore_opponent', 'penaltyscore_opponent', 'opponent_id','opponent_opId',
                    'opponent_name']
            
            col2 = [f'Score{side}', f'NinetyScore{side}', f'ExtraScore{side}', 
                    f'PenaltyScore{side}', f'{side.lower()}_team_id', f'{side.lower()}_team_opId',
                    f'{side.lower()}_team_name', f'Score{opponent_side}', f'NinetyScore{opponent_side}',
                    f'ExtraScore{opponent_side}', f'PenaltyScore{opponent_side}', f'{opponent_side.lower()}_team_id',
                    f'{opponent_side.lower()}_team_opId', f'{opponent_side.lower()}_team_name']
            
            for index, i in enumerate(col1):
                if col2[index] in transformed_df.columns:
                    transformed_df[i] = transformed_df[col2[index]]
            
            transformed_df['side'] = f'{side}'

            return transformed_df

        f1 = transform_side(f1, 'Home')
        opp_view = transform_side(f1, 'Away')

        f1 = pd.concat([f1,opp_view])
        f1 = f1.sort_values(by='game_date', ascending=False).reset_index(drop=True)
        columns_to_check = ['game_opId', 'game_id', 'game_date','competition_opId', 'competition_id', 'competition_name', 'season_opId', 'season_id',
                                            'season_name', 'MatchDay', 'match_type', 'period_id', 'Period', 'team_opId', 'team_id', 'team_name', 
                                            'opponent_opId', 'opponent_id', 'opponent_name','score','score_opponent', 'result', 
                                            'side', 'penaltyscore','penaltyscore_opponent',
                                            'round_number', 'round_name', 'round_pool','FirstLegId',
                                            'venue_id', 'venue_city',
                                            'home_team_opId', 'home_team_id', 'home_team_name', 'away_team_opId', 'away_team_id', 'away_team_name', 
                                            'timestamp_starting_glue', 'last_modified', 'detail_id', 'detail_id_description', 'game_system_id']

        missing_columns = [col for col in columns_to_check if col not in f1.columns]
        present_columns = [col for col in columns_to_check if col in f1.columns]

        f1 = f1[present_columns + [col for col in f1.columns if col not in present_columns]]

        f1['last_modified'] = pd.to_datetime(f1['last_modified'], format = '%Y-%m-%d %H:%M:%S')
        f1['game_date'] = pd.to_datetime(f1['game_date'], format = '%Y-%m-%d %H:%M:%S')
        del f1['matchInfo_time']

        # Convert string columns to float
        for col in f1.columns:
            try:
                if not pd.api.types.is_datetime64_any_dtype(f1[col]) and col not in (['season_name', 'game_opId', 'team_opId', 'opponent_opId', 'home_team_opId', 'away_team_opId']):
                    f1[col] = f1[col].astype(float)
            except ValueError:
                    pass

        # f1.dropna(axis=1, how='all', inplace=True)
        rome_timezone = pytz.timezone('Europe/Rome')
        f1['glue_date'] = datetime.now(rome_timezone)+ timedelta(hours=1)
        f1['code_version'] = '2024-02-28 v1'
        print_and_display(f1, should_print=False)

        S3_RESOURCE.Bucket(DESTINATION_BUCKET_GOLD_NAME).put_object(Key=filename,Body=f1.to_parquet())
        decremental_last_files.remove(key)
        S3_RESOURCE.Bucket(DESTINATION_BUCKET_RAW_NAME).put_object(Key=to_be_updated_file_location, Body='\n'.join(decremental_last_files))

put_log_in_events(LOGGROUPNAME, logStreamName, "Fine esecuzione job")