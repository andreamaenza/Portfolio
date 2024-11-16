from utilities.SDAPI_useful_functions import *
from datetime import timedelta

logStreamName = "MA13_possession_events_logs"

put_log_in_events(LOGGROUPNAME, logStreamName, "Inizio esecuzione job")

today = datetime.now()
formatted_today = today.strftime('%Y%m%d')

name_aws = 'possession_events'
prefix_aws = f'SDAPI/MA13_{name_aws}/'
to_be_updated_file_location = f'SDAPI/MAR_match_reference/matches_log/to_be_updated_matches_{formatted_today}.txt'

df_event_type_query = """
                SELECT
                    *
                FROM event_type_data_master;
            """
df_event_type = from_query_to_df(df_event_type_query, DATABASE, OUTPUT_LOCATION)
df_event_type
df_qualifiers_query = """
                SELECT
                    *
                FROM qualifiers_data_master;
            """
df_qualifiers = from_query_to_df(df_qualifiers_query, DATABASE, OUTPUT_LOCATION)
df_qualifiers.dropna(how='all', inplace=True)
df_qualifiers
days_of_week = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
sql_query_from_MA1_daily = {}
actual_season = 2023
first_season = 2019
start = actual_season-1
weekday = today.weekday()

common_part_from_MA1 = """
                SELECT
                    ma1.game_opid,
                    ma1.game_id,
                    ma1.game_date,
                    ma1.competition_opid,
                    ma1.competition_id,
                    ma1.competition_name,
                    ma1.season_opid,
                    ma1.season_id,
                    ma1.season_name,
                    ma1.matchday,
                    ma1.home_team_opid,
                    ma1.home_team_name,
                    ma1.away_team_opid,
                    ma1.away_team_name,
                    ma1.scorehome,
                    ma1.scoreaway,
                    ma1.last_modified
                FROM opta.ma1_detailed_fixtures_and_results ma1
                JOIN (
                    SELECT DISTINCT game_id
                    FROM opta.mar_match_reference
                    WHERE update_date {update_date_condition}
                ) mar ON ma1.game_id = mar.game_id
                WHERE ma1.side = 'Home'
                AND ma1.season_opid {season_opid_condition};
            """

sql_query_from_MA1 = common_part_from_MA1.format(
                    update_date_condition = 
                    """= (
                            SELECT MAX(update_date)
                            FROM opta.mar_match_reference
                        )""",
                    season_opid_condition =
                    f">= {actual_season}")

for i in range(start, first_season-1, -1):
    sql_query_from_MA1_daily[days_of_week[start-i]] = common_part_from_MA1.format(
                                                                update_date_condition = 
                                                                """>= (
                                                                        SELECT MAX(update_date) - INTERVAL '8' DAY
                                                                        FROM opta.mar_match_reference
                                                                    )""",
                                                                season_opid_condition =
                                                                f"= {i}")

if weekday in [0,1,2,3]:
    query_execution = f"{sql_query_from_MA1.replace(';', '')}\nUNION ALL\n{sql_query_from_MA1_daily[days_of_week[weekday]]}"
else:
    query_execution = sql_query_from_MA1

query_execution_df = from_query_to_df(query_execution, DATABASE, OUTPUT_LOCATION) 

objects = []
last_files = []
paginator = S3_CLIENT.get_paginator('list_objects_v2')
page_iterator = paginator.paginate(Bucket=DESTINATION_BUCKET_RAW_NAME, Prefix=f"{prefix_aws}")
# f"{prefix_aws}2019/"

for page in page_iterator:
    contents = page['Contents']
    objects.extend(contents)

for index,obj in enumerate(objects):
    if 'xml' in obj['Key']:
        last_files.append(obj['Key'])

last_files = [j for i in list(query_execution_df['game_id'].unique()) for j in last_files if i in j]

#  ------------------- Inizio Funzioni -----------------------------

def event_qualifier_mapping(temp_type, type_id, value, contestant_id, contestant_id_home, contestant_id_away):
    foul_reasons = ['10','11','12','95','132','184','191','192','242','264','265','289','294','295','296','313','314','398']
    card_reasons = ['10','11','12','13','34','35','36','37','38','39','40','132','158','159','161','162','163','164','165','166','171','184','192','243','244','245','355','356','357','392','393']

    type_dict = {'body_part':{'temp_type':['15','20','21','72','182','183']}, 
    'game_situation':{'temp_type':[str(i) for i in range(22,27)]},
    'shot_zone':{'temp_type':[str(i) for i in list(range(16,20)) + list(range(60,72))]},
    'goalmouth_zone':{'temp_type':[str(i) for i in list(range(73,82)) + list(range(83,88))]},
    'penalty_outcome':{'temp_type':[str(i) for i in range(186,189)]},
    'duel_type':{'temp_type':[str(i) for i in range(285,287)]},
    'revision_reason':{'temp_type':[str(i) for i in list(range(329,335)) + list(range(341,343))]},
    'VAR_outcome':{'temp_type':[str(i) for i in range(335,337)]},
    'suspension_outcome':{'temp_type':[str(i) for i in range(226,228)]},
    'delay_cause':{'type_id':['27'], 'temp_type':[str(i) for i in [41,200] + list(range(202,209)) + [246,299,303,344]]},
    'take_on_type':{'temp_type':[str(i) for i in range(464,466)]},
    'players_on_posts':{'temp_type':[str(i) for i in range(219,223)]},
    'foul_reason':{'type_id':['4'], 'temp_type':foul_reasons},
    'card_reason':{'type_id':['17'], 'temp_type':card_reasons},
    'yellow_card':{'temp_type':['31']},
    'second_yellow_card':{'temp_type':['32']},
    'red_card':{'temp_type':['33']},
    'GK_intervention_body_zone':{'temp_type':[str(i) for i in range(376,379)]},
    'reaching_touch':{'temp_type':[str(i) for i in list(range(178,182)) + list(range(388,390))]},
    'parry_style':{'temp_type':['88','128','175','176','177','381']},
    'parried_safe_danger':{'temp_type':[str(i) for i in range(173,175)]},
    'hit_post_after_save':{'temp_type':[str(i) for i in range(273,276)]},
    'keeper_event':{'temp_type':['123','124','198','199','232']},
    'touch_type_tackle':{'temp_type':[str(i) for i in range(383,386)]},
    'change_reason':{'type_id':[str(i) for i in range(18,21)]+['32']+[str(i) for i in range(34,37)]+['40','71'], 'temp_type':[str(i) for i in range(41,43)]},
    'low_goal_kick':{'temp_type':['237']},
    'error_outcome':{'temp_type':[str(i) for i in range(169,171)]},
    'block_event':{'temp_type':['94','185','228','82']},
    'swerwed':{'temp_type':[str(i) for i in range(120,123)]},
    'shot_strength':{'temp_type':[str(i) for i in range(113,115)]},
    'corner_type':{'temp_type':[str(i) for i in range(223,226)]},
    }

    list_type_dict = {i: [] for i in type_dict}
    find_flag = False

    df_qualifiers_dict = dict(zip(df_qualifiers['id'],df_qualifiers['past events']))
    if temp_type in df_qualifiers_dict:
        q_name = df_qualifiers_dict[temp_type]

        if value is None:
            for key, value in type_dict.items():
                if 'type_id' in value and type_id not in value['type_id']:
                    continue
                
                if 'temp_type' in value and temp_type in value['temp_type']:
                    find_key = key
                    find_flag = True
                    break

            if find_flag:
                if find_key not in ['yellow_card','second_yellow_card','red_card','low_goal_kick']:
                    list_type_dict[find_key].append(q_name)
                    if find_key in ['players_on_posts','GK_intervention_body_zone']:
                        event_qualifier_dict[find_key] = list_type_dict[find_key]
                    event_qualifier_dict[find_key] = list_type_dict[find_key] if len(list_type_dict[find_key]) > 1 else q_name
                else:
                    event_qualifier_dict[find_key] = 1

                if find_key in ['card_reason']:
                    if temp_type =='31':
                        event_qualifier_dict['yellow_card'] = 1
                    if temp_type =='32':
                        event_qualifier_dict['second_yellow_card'] = 1
                    if temp_type =='33':
                        event_qualifier_dict['red_card'] = 1
            else:
                event_qualifier_dict[q_name] = 1
        elif value is not None:
            if type_id in ['34','40']:
                if contestant_id == contestant_id_home:
                    event_qualifier_dict[q_name + '_home'] = value     
                elif contestant_id == contestant_id_away:
                    event_qualifier_dict[q_name + '_away'] = value    
            elif (type_id =='18'):
                event_qualifier_dict[q_name + '_suboff'] = value             
            elif (type_id =='19'):
                    event_qualifier_dict[q_name + '_subon'] = value    
            else: 
                event_qualifier_dict[q_name + '_value'] = value

def from_raw_text_to_list():
    for column_name, column_data in final_players_minute_per_player.items():
        if '_home' in column_name or '_away' in column_name:
            if column_data.dtype == 'O':
                final_players_minute_per_player[column_name] = column_data.str.replace(' ', '')
            final_players_minute_per_player[column_name] = final_players_minute_per_player[column_name].apply(lambda x: x.split(',') if isinstance(x, str) and ',' in x else x)

def involved_players_alg(df_events, side):
    df_events[f'Involved_{side}_on_field'] = None
    df_events[f'Involved_{side}_substitutes'] = None
    df_events[f'Jersey_number_{side}_on_field'] = None
    df_events[f'Jersey_number_{side}_substitutes'] = None
    df_events[f'Team_player_formation_{side}_on_field'] = None
    df_events[f'Team_player_formation_{side}_substitutes'] = None
    max_len_formations = 11
        
    for index, involved_home in enumerate(df_events[f'Involved_{side}']):
        if isinstance(df_events[f'Involved_{side}'][index], list):
            most_recent_involved_all_on_field = df_events[f'Involved_{side}'][index][:max_len_formations].copy()
            most_recent_jersey_number_all_on_field = df_events[f'Jersey number_{side}'][index][0:max_len_formations].copy()
            most_recent_involved_all_substitutes = df_events[f'Involved_{side}'][index][max_len_formations:].copy()
            most_recent_jersey_number_all_substitutes = df_events[f'Jersey number_{side}'][index][max_len_formations:].copy()
            most_recent_team_player_formation_all_on_field = df_events[f'Team player formation_{side}'][index][0:max_len_formations].copy()
            most_recent_team_player_formation_all_substitutes = df_events[f'Team player formation_{side}'][index][max_len_formations:].copy()
            df_events.at[index, f'Involved_{side}_on_field'] = most_recent_involved_all_on_field.copy()
            df_events.at[index, f'Jersey_number_{side}_on_field'] = most_recent_jersey_number_all_on_field.copy()
            df_events.at[index, f'Involved_{side}_substitutes'] = most_recent_involved_all_substitutes.copy()
            df_events.at[index, f'Jersey_number_{side}_substitutes'] = most_recent_jersey_number_all_substitutes.copy()
            df_events.at[index,f'Team_player_formation_{side}_on_field'] = most_recent_team_player_formation_all_on_field.copy()
            df_events.at[index,f'Team_player_formation_{side}_substitutes'] = most_recent_team_player_formation_all_substitutes.copy()
        if ('second_yellow_card' in df_events.columns) and (df_events['second_yellow_card'][index] == 1) and (df_events['event_contestantId'][index] == df_events[f'contestant_id_{side}'][index]) and (pd.isna(df_events['event_playerId'][index]) == False):
            player_id = str(df_events['event_playerId'][index])
            if player_id in most_recent_involved_all_on_field:
                position_in_list = most_recent_involved_all_on_field.index(str(player_id))
                max_len_formations = max_len_formations -1
                most_recent_involved_all_on_field.remove(player_id)
                most_recent_jersey_number_all_on_field.pop(position_in_list)
                df_events.at[index+1, f'Involved_{side}_on_field'] = most_recent_involved_all_on_field.copy()
                df_events.at[index+1, f'Jersey_number_{side}_on_field'] = most_recent_jersey_number_all_on_field.copy()
                df_events.at[index+1, f'Involved_{side}_substitutes'] = most_recent_involved_all_substitutes.copy()
                df_events.at[index+1, f'Jersey_number_{side}_substitutes'] = most_recent_jersey_number_all_substitutes.copy()
                df_events.at[index+1,f'Team_player_formation_{side}_on_field'] = most_recent_team_player_formation_all_on_field.copy()
                df_events.at[index+1,f'Team_player_formation_{side}_substitutes'] = most_recent_team_player_formation_all_substitutes.copy()
            elif player_id in most_recent_involved_all_substitutes:
                position_in_list = most_recent_involved_all_substitutes.index(str(player_id))
                most_recent_involved_all_substitutes.remove(player_id)
                most_recent_jersey_number_all_substitutes.pop(position_in_list)
                df_events.at[index+1, f'Involved_{side}_on_field'] = most_recent_involved_all_on_field.copy()
                df_events.at[index+1, f'Jersey_number_{side}_on_field'] = most_recent_jersey_number_all_on_field.copy()
                df_events.at[index+1, f'Involved_{side}_substitutes'] = most_recent_involved_all_substitutes.copy()
                df_events.at[index+1, f'Jersey_number_{side}_substitutes'] = most_recent_jersey_number_all_substitutes.copy()
                df_events.at[index+1,f'Team_player_formation_{side}_on_field'] = most_recent_team_player_formation_all_on_field.copy()
                df_events.at[index+1,f'Team_player_formation_{side}_substitutes'] = most_recent_team_player_formation_all_substitutes.copy()
        elif ('red_card' in df_events.columns) and (df_events['red_card'][index] == 1) and (df_events['event_contestantId'][index] == df_events[f'contestant_id_{side}'][index]) and (pd.isna(df_events['event_playerId'][index]) == False) and (df_events['event_typeId'][index] != '84'):
            player_id = str(df_events['event_playerId'][index])
            if player_id in most_recent_involved_all_on_field:
                position_in_list = most_recent_involved_all_on_field.index(str(player_id))
                max_len_formations = max_len_formations -1
                most_recent_involved_all_on_field.remove(player_id)
                most_recent_jersey_number_all_on_field.pop(position_in_list)
                df_events.at[index+1, f'Involved_{side}_on_field'] = most_recent_involved_all_on_field.copy()
                df_events.at[index+1, f'Jersey_number_{side}_on_field'] = most_recent_jersey_number_all_on_field.copy()
                df_events.at[index+1, f'Involved_{side}_substitutes'] = most_recent_involved_all_substitutes.copy()
                df_events.at[index+1, f'Jersey_number_{side}_substitutes'] = most_recent_jersey_number_all_substitutes.copy()
                df_events.at[index+1,f'Team_player_formation_{side}_on_field'] = most_recent_team_player_formation_all_on_field.copy()
                df_events.at[index+1,f'Team_player_formation_{side}_substitutes'] = most_recent_team_player_formation_all_substitutes.copy()
            elif player_id in most_recent_involved_all_substitutes:
                position_in_list = most_recent_involved_all_substitutes.index(str(player_id))
                most_recent_involved_all_substitutes.remove(player_id)
                most_recent_jersey_number_all_substitutes.pop(position_in_list)
                df_events.at[index+1, f'Involved_{side}_on_field'] = most_recent_involved_all_on_field.copy()
                df_events.at[index+1, f'Jersey_number_{side}_on_field'] = most_recent_jersey_number_all_on_field.copy()
                df_events.at[index+1, f'Involved_{side}_substitutes'] = most_recent_involved_all_substitutes.copy()
                df_events.at[index+1, f'Jersey_number_{side}_substitutes'] = most_recent_jersey_number_all_substitutes.copy()
                df_events.at[index+1,f'Team_player_formation_{side}_on_field'] = most_recent_team_player_formation_all_on_field.copy()
                df_events.at[index+1,f'Team_player_formation_{side}_substitutes'] = most_recent_team_player_formation_all_substitutes.copy()
        elif (df_events['event_typeId'][index] == '20') and (df_events['event_contestantId'][index] == df_events[f'contestant_id_{side}'][index]) and (pd.isna(df_events['event_playerId'][index]) == False):
            player_id = str(df_events['event_playerId'][index])
            if player_id in most_recent_involved_all_on_field:
                position_in_list = most_recent_involved_all_on_field.index(str(player_id))
                max_len_formations = max_len_formations -1
                most_recent_involved_all_on_field.remove(player_id)
                most_recent_jersey_number_all_on_field.pop(position_in_list)
                df_events.at[index+1, f'Involved_{side}_on_field'] = most_recent_involved_all_on_field.copy()
                df_events.at[index+1, f'Jersey_number_{side}_on_field'] = most_recent_jersey_number_all_on_field.copy()
                df_events.at[index+1, f'Involved_{side}_substitutes'] = most_recent_involved_all_substitutes.copy()
                df_events.at[index+1, f'Jersey_number_{side}_substitutes'] = most_recent_jersey_number_all_substitutes.copy()
                df_events.at[index+1,f'Team_player_formation_{side}_on_field'] = most_recent_team_player_formation_all_on_field.copy()
                df_events.at[index+1,f'Team_player_formation_{side}_substitutes'] = most_recent_team_player_formation_all_substitutes.copy()
            elif player_id in most_recent_involved_all_substitutes:
                position_in_list = most_recent_involved_all_substitutes.index(str(player_id))
                most_recent_involved_all_substitutes.remove(player_id)
                most_recent_jersey_number_all_substitutes.pop(position_in_list)
                df_events.at[index+1, f'Involved_{side}_on_field'] = most_recent_involved_all_on_field.copy()
                df_events.at[index+1, f'Jersey_number_{side}_on_field'] = most_recent_jersey_number_all_on_field.copy()
                df_events.at[index+1, f'Involved_{side}_substitutes'] = most_recent_involved_all_substitutes.copy()
                df_events.at[index+1, f'Jersey_number_{side}_substitutes'] = most_recent_jersey_number_all_substitutes.copy()
                df_events.at[index+1,f'Team_player_formation_{side}_on_field'] = most_recent_team_player_formation_all_on_field.copy()
                df_events.at[index+1,f'Team_player_formation_{side}_substitutes'] = most_recent_team_player_formation_all_substitutes.copy()
        if df_events['event_typeId'][index] == '18':   
            if (df_events['event_contestantId'][index] == df_events[f'contestant_id_{side}'][index]):
                player_id = str(df_events['event_playerId'][index])
                jersey_number = df_events['Jersey number_suboff'][index]   
                if player_id in most_recent_involved_all_on_field:
                    most_recent_involved_all_on_field.remove(player_id)
                    most_recent_jersey_number_all_on_field.remove(jersey_number)
                    df_events.at[index+1, f'Involved_{side}_on_field'] = most_recent_involved_all_on_field.copy()
                    df_events.at[index+1, f'Jersey_number_{side}_on_field'] = most_recent_jersey_number_all_on_field.copy()
                    df_events.at[index+1, f'Involved_{side}_substitutes'] = most_recent_involved_all_substitutes.copy()
                    df_events.at[index+1, f'Jersey_number_{side}_substitutes'] = most_recent_jersey_number_all_substitutes.copy()
        if df_events['event_typeId'][index] == '19':
            if (df_events['event_contestantId'][index] == df_events[f'contestant_id_{side}'][index]):
                player_id = str(df_events['event_playerId'][index])
                jersey_number = df_events['Jersey number_subon'][index]
                if player_id in most_recent_involved_all_substitutes:
                    most_recent_involved_all_substitutes.remove(player_id)
                    most_recent_involved_all_on_field.insert(int(df_events['Formation slot_subon'][index])-1, player_id) 
                    df_events.at[index, f'Involved_{side}_on_field'] = most_recent_involved_all_on_field.copy()
                    df_events.at[index, f'Involved_{side}_substitutes'] = most_recent_involved_all_substitutes.copy()
                if jersey_number in most_recent_jersey_number_all_substitutes:                    
                    most_recent_jersey_number_all_substitutes.remove(jersey_number)           
                    most_recent_jersey_number_all_on_field.insert(int(df_events['Formation slot_subon'][index])-1, jersey_number)
                    df_events.at[index, f'Jersey_number_{side}_on_field'] = most_recent_jersey_number_all_on_field.copy()
                    df_events.at[index, f'Jersey_number_{side}_substitutes'] = most_recent_jersey_number_all_substitutes.copy()

def map_roles(module, player_formation):
    role_dict = role_for_module.get(module, {})
    return [role_dict.get(position, 'Unknown') for position in player_formation]

def current_role_position_alg():
    for j in current_dict:
        for ind,i in enumerate (df_events['player_id']):
            if pd.isna(i) == False:
                if i in df_events['involved_home_on_field'][ind]:
                    current_index = df_events['involved_home_on_field'][ind].index(i)
                    
                    if j == 'current_role':
                        field = 'team_roles_home'
                    else:
                        field = 'team_player_formation_home_on_field'
                    current_dict[j].append(df_events[field][ind][current_index])
                elif i in df_events['involved_away_on_field'][ind]:
                    current_index = df_events['involved_away_on_field'][ind].index(i)
                    if j == 'current_role':
                        field = 'team_roles_away'
                    else:
                        field = 'team_player_formation_away_on_field'
                    current_dict[j].append(df_events[field][ind][current_index])
                else:
                    current_dict[j].append('')
            else:
                current_dict[j].append('')

        df_events[j] = current_dict[j].copy()

def append_receiver_vectors(index, pos_to_sum):
    pass_receiver.append(df_events['player_id'][index+pos_to_sum])
    receiver_role.append(df_events['current_role'][index+pos_to_sum])
    receiver_position.append(df_events['current_position'][index+pos_to_sum])
    if df_events['event_typeid'][index+1] in ['13','14','15','16']:
        pass_with_shot.append(1)
    else:
        pass_with_shot.append(0)

def append_empty_receiver_vectors():
    pass_receiver.append('')
    receiver_role.append('')
    receiver_position.append('')
    pass_with_shot.append(0)

def pass_receiver_alg():
    event_typeid = df_events['event_typeid']
    event_outcome = df_events['event_outcome']
    event_contestantid = df_events['event_contestantid']
    player_id = df_events['player_id']

    for index in range(len(event_typeid)):
        if event_typeid[index] =='1' and event_outcome[index]=='1':
            if event_contestantid[index] == event_contestantid[index+1] and player_id[index] != player_id[index+1]:
                append_receiver_vectors(index, 1)
            elif event_contestantid[index] != event_contestantid[index+1]:
                if event_contestantid[index] == event_contestantid[index+2] and player_id[index]!=player_id[index+2] and not pd.isna(player_id[index+2]):
                    append_receiver_vectors(index, 2)
                else:
                    append_empty_receiver_vectors()
            else:
                append_empty_receiver_vectors()
        else:
            append_empty_receiver_vectors()

def open_play_alg():
    event_typeid = df_events['event_typeid']
    throw_in = df_events['throw-in']
    cross = df_events['cross']
    keeper_event = df_events['keeper_event']
    kick_off_value = df_events['kick_off_value']

    for index in range(len(event_typeid)):
        if event_typeid[index] in ('1', '2'): #1 è pass, 2 offside pass
            if (throw_in[index] =='1' or 
                cross[index] =='1' or 
                keeper_event[index] in ('Goal Kick', 'Keeper Throw') or 
                kick_off_value[index] in ('G', 'S')):
                
                open_play.append(0)                
            else:
                open_play.append(1)
        elif event_typeid[index] in ('3', '4', '7', '8', '44', '45', '49', '50', '74', '61', '82'):
            #3 è take on, 4 foul, 7 tackle, 8 interception, 44 aerial, 45 challenge, 49 ball recovery, 50 dispossessed,74 blocked pass, 61 ball touch,82 control
            open_play.append(1)
        else:
            open_play.append(0)

def append_score(score, score_list, none_list, value_none=None):
    score += 1
    score_list.append(score)
    none_list.append(value_none)

def temp_score_alg():
    home_score = 0
    away_score = 0
    event_typeid = df_events['event_typeid']
    event_contestantid = df_events['event_contestantid']
    contestant_id_home = df_events['contestant_id_home']
    contestant_id_away = df_events['contestant_id_away']
    event_periodid = df_events['event_periodid']

    for index in range(len(event_typeid)):
        if event_typeid[index] =='16' and event_periodid[index] != '5':
            if event_contestantid[index] == contestant_id_home[index]:
                if  'own_goal' in df_events.columns and df_events['own_goal'][index] == 1:
                    append_score(away_score, away_team_temp_score, home_team_temp_score)    
                else:
                    append_score(home_score, home_team_temp_score, away_team_temp_score)
            elif event_contestantid[index] == contestant_id_away[index]:
                if  'own_goal' in df_events.columns and df_events['own_goal'][index] == 1:
                    append_score(home_score, home_team_temp_score, away_team_temp_score)
                else:
                    append_score(away_score, away_team_temp_score, home_team_temp_score)
            else:
                home_team_temp_score.append(None)
                away_team_temp_score.append(None)
        else:
            home_team_temp_score.append(None)
            away_team_temp_score.append(None)

def shootout_temp_score_alg():
    home_shootout_temp = 0
    away_shootout_temp = 0
    event_typeid = df_events['event_typeid']
    event_contestantid = df_events['event_contestantid']
    contestant_id_home = df_events['contestant_id_home']
    contestant_id_away = df_events['contestant_id_away']
    event_periodid = df_events['event_periodid']

    for index in range(len(event_typeid)):
        if event_typeid[index] =='16' and event_periodid[index] == '5':
            if event_contestantid[index] == contestant_id_home[index]:
                append_score(home_shootout_temp, home_shootout_temp_score, away_shootout_temp_score, 0)
            elif event_contestantid[index] == contestant_id_away[index]:
                append_score(away_shootout_temp, away_shootout_temp_score, home_shootout_temp_score, 0)
            else:
                home_shootout_temp_score.append(0)
                away_shootout_temp_score.append(0)
        else:
            home_shootout_temp_score.append(0)
            away_shootout_temp_score.append(0)

#  ------------------- Fine Funzioni -----------------------------

module_dict = {
 '2': '4-4-2',
 '3': '4-1-2-1-2',
 '4': '4-3-3',
 '5': '4-5-1',
 '6': '4-4-1-1', 
 '7': '4-1-4-1',
 '8':'4-2-3-1',
 '9': '4-3-2-1',
 '10': '5-3-2', 
 '11': '5-4-1',
 '12': '3-5-2',
 '13': '3-4-3',
 '15': '4-2-2-2',
 '16' : '3-5-1-1', 
 '17': '3-4-2-1',
 '18': '3-4-1-2',
 '19': '3-1-4-2',
 '20':'3-4-3d',
 '21': '4-1-3-2',
 '22': '4-2-4',
 '23': '4-3-1-2',
 '24': '3-2-4-1',
 '25': '3-3-3-1'}

role_for_module = {
    '4-4-2' : {'1': 'Goalkeeper', '2': 'Right back', '3': 'Left back', '4': 'Right defensive midfielder', '5': 'Right central defender', '6': 'Left central defender', '7': 'Right midfielder', '8': 'Left defensive midfielder', '9': 'Left centre forward', '10': 'Right centre forward', '11': 'Left midfielder' },
    
    '4-1-2-1-2' : {'1': 'Goalkeeper', '2': 'Right back', '3': 'Left back', '4': 'Defensive midfielder', '5': 'Right central defender', '6': 'Left central defender', '7': 'Right central midfielder', '8': 'Central attacking midfielder', '9': 'Left centre forward', '10': 'Right centre forward', '11':'Left central midfielder' },

    '4-3-1-2': {'1': 'Goalkeeper', '2': 'Right back', '3': 'Left back', '4': 'Defensive midfielder', '5': 'Right central defender', '6': 'Left central defender', '7': 'Right central midfielder', '8': 'Central attacking midfielder', '9': 'Right centre forward', '10': 'Left centre forward', '11': 'Left central midfielder' },
    
    '4-3-3' : {'1': 'Goalkeeper', '2': 'Right back', '3': 'Left back', '4': 'Defensive midfielder', '5': 'Right central defender', '6': 'Left central defender', '7': 'Right central midfielder', '8': 'Left central midfielder', '9': 'Centre forward', '10': 'Right winger', '11': 'Left winger'},

    '4-5-1' : {'1': 'Goalkeeper', '2': 'Right back', '3': 'Left back', '4': 'Right central midfielder', '5': 'Right central defender', '6': 'Left central defender', '7': 'Right midfielder', '8': 'Left central midfielder', '9': 'Centre forward', '10': 'Defensive midfielder', '11': 'Left midfielder'},

    '4-4-1-1' : {'1': 'Goalkeeper', '2': 'Right back', '3': 'Left back', '4': 'Right defensive midfielder', '5': 'Right central defender', '6': 'Left central defender', '7': 'Right midfielder', '8': 'Left defensive midfielder', '9': 'Centre forward', '10': 'Central attacking midfielder', '11': 'Left midfielder' },

    '4-1-4-1' : {'1': 'Goalkeeper', '2': 'Right back', '3': 'Left back', '4': 'Defensive midfielder', '5': 'Right central defender', '6': 'Left central defender', '7': 'Right attacking midfielder', '8': 'Right central attacking midfielder', '9': 'Centre forward', '10': 'Left central attacking midfielder', '11': 'Left attacking midfielder'},

    '4-2-3-1' : {'1': 'Goalkeeper', '2': 'Right back', '3': 'Left back', '4': 'Left defensive midfielder', '5': 'Right central defender', '6': 'Left central defender', '7': 'Right attacking midfielder', '8': 'Right defensive midfielder', '9': 'Centre forward', '10': 'Central attacking midfielder', '11': 'Left attacking midfielder'},

    '4-3-2-1': {'1': 'Goalkeeper', '2': 'Right back', '3': 'Left back', '4': 'Defensive midfielder', '5': 'Right central defender', '6': 'Left central defender', '7': 'Left central midfielder', '8': 'Right central midfielder', '9': 'Centre forward', '10': 'Right central attacking midfielder', '11': 'Left central attacking midfielder'},

    '5-3-2' : {'1': 'Goalkeeper', '2': 'Right wing back', '3': 'Left wing back', '4': 'Left centre back', '5': 'Centre back', '6': 'Right centre back', '7': 'Right central midfielder', '8': 'Defensive midfielder', '9': 'Left centre forward', '10': 'Right centre forward', '11': 'Left central midfielder' },

    '5-4-1' : {'1': 'Goalkeeper', '2': 'Right wing back', '3': 'Left wing back', '4': 'Left centre back', '5': 'Centre back', '6': 'Right centre back', '7': 'Right midfielder', '8': 'Right defensive midfielder', '9': 'Centre forward', '10': 'Left defensive midfielder', '11': 'Left midfielder'},

    '3-5-2' : {'1': 'Goalkeeper', '2': 'Right wing back', '3': 'Left wing back', '4': 'Left centre back', '5': 'Centre back', '6': 'Right centre back', '7': 'Right central midfielder', '8': 'Left central midfielder', '9': 'Left centre forward', '10': 'Right centre forward', '11': 'Defensive midfielder'},

    '3-4-3' : {'1': 'Goalkeeper', '2': 'Right wing back', '3': 'Left wing back', '4': 'Left centre back', '5': 'Centre back', '6': 'Right centre back', '7': 'Right defensive midfielder', '8': 'Left defensive midfielder', '9': 'Centre forward', '10': 'Right winger', '11': 'Left winger'},

    '4-2-2-2' : {'1': 'Goalkeeper', '2': 'Right back', '3': 'Left back', '4': 'Right defensive midfielder', '5': 'Right central defender', '6': 'Left central defender', '7': 'Right central attacking midfielder', '8': 'Left defensive midfielder', '9': 'Left centre forward', '10': 'Right centre forward', '11': 'Left central attacking midfielder'},

    '3-5-1-1' : {'1': 'Goalkeeper', '2': 'Right wing back', '3': 'Left wing back', '4': 'Left centre back', '5': 'Centre back', '6': 'Right centre back', '7': 'Right central midfielder', '8': 'Left central midfielder', '9': 'Centre forward', '10': 'Central attacking midfielder', '11': 'Defensive midfielder'},

    '3-4-2-1' : {'1': 'Goalkeeper', '2': 'Right wing back', '3': 'Left wing back', '4': 'Left centre back', '5': 'Centre back', '6': 'Right centre back', '7': 'Right defensive midfielder', '8': 'Left defensive midfielder', '9': 'Centre forward', '10': 'Right central attacking midfielder', '11': 'Left central attacking midfielder'},

    '3-4-1-2' : {'1': 'Goalkeeper', '2': 'Right wing back', '3': 'Left wing back', '4': 'Left centre back', '5': 'Centre back', '6': 'Right centre back', '7': 'Right defensive midfielder', '8': 'Left defensive midfielder', '9': 'Central attacking midfielder', '10': 'Right centre forward', '11': 'Left centre forward'},

    '3-1-4-2' : {'1': 'Goalkeeper', '2': 'Right wing back', '3': 'Left wing back', '4': 'Centre back', '5': 'Right centre back', '6': 'Left centre back', '7': 'Right central attacking midfielder', '8': 'Defensive midfielder', '9': 'Right centre forward', '10': 'Left centre forward', '11': 'Left central attacking midfielder'},

    '3-4-3d' : {'1': 'Goalkeeper', '2': 'Right wing back', '3': 'Left wing back', '4': 'Left centre back', '5': 'Centre back', '6': 'Right centre back', '7': 'Central attacking midfielder', '8': 'Defensive midfielder', '9': 'Centre forward', '10': 'Right winger', '11': 'Left winger'},

    '4-1-3-2' : {'1': 'Goalkeeper', '2': 'Right back', '3': 'Left back', '4': 'Defensive midfielder', '5': 'Right central defender', '6': 'Left central defender', '7': 'Right attacking midfielder', '8': 'Central attacking midfielder', '9': 'Right centre forward', '10': 'Left centre forward', '11': 'Left attacking midfielder'},

    '4-2-4' : {'1': 'Goalkeeper', '2': 'Right back', '3': 'Left back', '4': 'Right defensive midfielder', '5': 'Right central defender', '6': 'Left central defender', '7': 'Right winger', '8': 'Left defensive midfielder', '9': 'Right centre forward', '10': 'Left centre forward', '11': 'Left winger' },

    '3-2-4-1' : {'1': 'Goalkeeper', '2': 'Right defensive midfielder', '3': 'Left defensive midfielder', '4': 'Left centre back', '5': 'Centre back', '6': 'Right centre back', '7': 'Right central attacking midfielder', '8': 'Left central attacking midfielder', '9': 'Centre forward', '10': 'Right attacking midfielder', '11': 'Left attacking midfielder'},
    
    '3-3-3-1' : {'1': 'Goalkeeper', '2': 'Right central midfielder', '3': 'Left central midfielder', '4': 'Left centre back', '5': 'Centre back', '6': 'Right centre back', '7': 'Central attacking midfielder', '8': 'Defensive midfielder', '9': 'Centre forward', '10': 'Right attacking midfielder', '11': 'Left attacking midfielder'}
}

columns_to_check = ['game_opid', 'game_id', 'game_date', 'player_playerId', 'player_shortFirstName', 'player_shortLastName', 'player_knownName', 'player_matchName', 'player_shirtNumber', 'player_position',     'player_subPosition', 'player_positionSide', 'player_formationPlace',
                    'competition_opid', 'competition_id', 'competition_name', 'season_opid', 'season_id',
                    'season_name', 'period_id', 'period', 'matchday', 'team_opid', 'team_id', 'team_name', 
                    'opponent_opid', 'opponent_id', 'opponent_name','score','score_opponent', 
                    'side', 'lineUp_formationUsed', 'lineUp_formationUsed_opponent',
                    'teamOfficial_id', 'teamOfficial_shortFirstName', 'teamOfficial_type', 'teamOfficial_shortLastName',
                    'teamOfficial_id_opponent', 'teamOfficial_shortFirstName_opponent', 'teamOfficial_type_opponent', 'teamOfficial_shortLastName_opponent',
                    'kit_id', 'kit_colour1', 'kit_colour2', 'kit_type', 'kit_id_opponent', 'kit_colour1_opponent', 'kit_colour2_opponent', 'kit_type_opponent',
                    'last_modified', 'detail_id', 'detail_id_description']

columns_to_ensure = ['contestant_id_home', 'contestant_id_away', 'home_team_name', 'away_team_name', 'scorehome', 'scoreaway',
        'home_team_temp_score', 'away_team_temp_score', 'home_shootout_score', 'away_shootout_score',
        'home_shootout_temp_score', 'away_shootout_temp_score',
        'team_formation_home', 'team_formation_away', 'team_module_home', 'team_module_away',
        'involved_home_on_field', 'involved_away_on_field', 'involved_home_substitutes', 'involved_away_substitutes',
        'team_roles_home', 'team_roles_away', 'captain_home', 'captain_away', 'team_kit_home', 'team_kit_away',
        'team_player_formation_home_on_field', 'team_player_formation_away_on_field',
        'team_player_formation_home_substitutes', 'team_player_formation_away_substitutes',
        'jersey_number_home_on_field', 'jersey_number_away_on_field', 'jersey_number_home_substitutes',
        'jersey_number_away_substitutes']

columns_to_check = ['event_timestamp','last_modified', 'season_opid', 'season_id', 'season_name', 'competition_opid', 'competition_id', 'competition_name',  
                'game_opid', 'game_id', 'game_date', 'matchday', 'home_team_opid', 'home_team_id', 'away_team_opid', 'away_team_id', 'home_team_name', 
                'away_team_name', 'home_score', 'away_score', 'id','event_id', 'type_id','open_play','event_type', 
                'team_id','opponent_id', 'team_name', 'opponent_name', 'player_id', 'current_playing_position','current_position','period_id', 'minute', 'sec', 'x', 'y', 'outcome','team_formation_home','team_module_home',
                'involved_home_on_field','team_roles_home','team_formation_away','team_module_away','involved_away_on_field','team_roles_away','pass_receiver','receiver_position','receiver_role','pass_with_shot']

list_int_col = ['team_kit_home',
                'team_kit_away',
                'team_kit',
                'opponent_kit']

matchinfo_columns = ['id']
contestants_columns = ['id']
contestant_suffixes= ['_home','_away']
event_columns = ['id', 'playerId', 'sequenceId', 'possessionId', 'eventId', 'typeId', 'periodId', 'timeMin', 'timeSec', 'outcome', 'x', 'y', 'contestantId', 'timeStamp']

conta_files = 0

last_files = last_files[:10]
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
    
    if '<possessionEvents' in feed_text:
        root = tree.getroot()
    
        support = []
        appo_players = []
        support_players = []
        contamatch = 0
        contaplayers = 0
        contamatch_players = 0
    
        for index, child in enumerate(root):
            if child.tag == 'matchInfo':
                extract_attribute_function(element=child, column_list=matchinfo_columns, support=appo_players, contamatch=contamatch_players, append=True, text=False)

                for lev1 in child:
                    if lev1.tag == 'contestants':
                        for index, lev2 in enumerate(lev1):
                            position = lev2.get("position")
                            if position is not None:
                                contestant_suffixes[index] = f'_{position}'
                            extract_attribute_function(element=lev2, column_list=contestants_columns, support=appo_players, contamatch=contamatch_players, suffix=contestant_suffixes[index], append=False, text=False)

            if child.tag == 'liveData':
                for lev1 in child:
                    if lev1.tag == 'events':
                        for lev2 in lev1:
                            event_qualifier_dict = {}
                            type_id = lev2.get('typeId')
                            contestant_id = lev2.get('contestantId')
                            contestant_id_home = appo_players[contamatch_players]['contestant_id_home']
                            contestant_id_away = appo_players[contamatch_players]['contestant_id_away']
                            support_players.append(appo_players[contamatch_players])
                            extract_attribute_function(element=lev2, column_list=event_columns, support=support_players, contamatch=contaplayers, append=False, text=False)
                            
                            for lev3 in lev2:
                                if lev3.tag == 'qualifier':
                                    extract_attribute_function(element=lev3, column_list=['id', 'qualifierId', 'value'], support=support_players, contamatch=contaplayers, add_in_list=True, append=False, text=False)
                                    temp_type=lev3.get('qualifierId')
                                    value=lev3.get('value')
                                    event_qualifier_mapping(temp_type, type_id, value, contestant_id, contestant_id_home, contestant_id_away)
                            support_players[contaplayers] = support_players[contaplayers] | event_qualifier_dict
                            contaplayers+=1
        contamatch_players+=1

    MA2_players_stats_df = pd.DataFrame(support_players)

    if not MA2_players_stats_df.empty:
        meg = query_execution_df.merge(MA2_players_stats_df, left_on=['game_id'], right_on=['matchInfo_id']).merge(df_event_type[['type_id', 'event_type']], left_on=['event_typeId'], right_on = ['type_id'], how = 'left')
        meg.drop(columns='type_id', inplace=True)

        meg['event_timeStamp_long'] = pd.to_datetime(MA2_players_stats_df['event_timeStamp'])

        for i in ['game_date','period_start_1','period_start_2','period_start_3','period_start_4','period_end_1','period_end_2','period_end_3','period_end_4','last_modified', 'event_timeStamp']:
            if i in meg.columns:    
                if i in ['game_date', 'period_start_1','period_start_2','period_end_1','period_end_2','last_modified']:
                    meg[i] = pd.to_datetime(meg[i], format = '%Y-%m-%d %H:%M:%S')
                else:
                    meg[i] = meg[i].apply(lambda row: (convert_to_rome_time(row.split('.')[0] + 'Z')[1].replace(' ','T'))+'Z' if '.' in row else row)
                    meg[i] = pd.to_datetime(meg[i], format = '%Y-%m-%dT%H:%M:%SZ')    
        
        missing_columns = [col for col in columns_to_check if col not in meg.columns]
        present_columns = [col for col in columns_to_check if col in meg.columns]
        
        final = meg[present_columns + [col for col in meg.columns if col not in present_columns]]
        final_players = final.drop(columns='matchInfo_id').reset_index(drop=True)
        final_players['index'] = final_players.index
        
        final_players_minute_per_player = final_players.copy()
        
        final_players_minute_per_player.rename(columns={'player_playerId':'player_id', 
                                                        'player_shortFirstName':'first_name', 
                                                        'player_shortLastName':'last_name', 
                                                        'player_knownName':'known_name', 
                                                        'player_matchName':'player_match_name'}, inplace=True)

        from_raw_text_to_list()
        df_events = final_players_minute_per_player.copy()

        for i in ['home', 'away']:
            involved_players_alg(df_events, side=i)

        columns_to_fill = df_events.filter(regex='(_home|_away)').columns
        df_events[columns_to_fill] = df_events[columns_to_fill].fillna(method='ffill')
        df_events.loc[0, columns_to_fill] = df_events.loc[1, columns_to_fill]
        df_events.columns = df_events.columns.str.lower()
        df_events.columns = df_events.columns.str.replace(' ', '_')

        df_events['event_type'] = df_events['event_typeid'].map(df_event_type.set_index('type_id')['event_type'])
        df_events.rename(columns={'event_playerid':'player_id'}, inplace=True)
        df_events['team_module_home'] = df_events['team_formation_home'].apply(module_dict.get)
        df_events['team_module_away'] = df_events['team_formation_away'].apply(module_dict.get)

        team_roles_home = []
        team_roles_away = []

        for index, row in df_events.iterrows(): 
            roles_home = map_roles(row['team_module_home'], row['team_player_formation_home_on_field'])
            team_roles_home.append(roles_home)
            roles_away = map_roles(row['team_module_away'], row['team_player_formation_away_on_field'])
            team_roles_away.append(roles_away)

        df_events['team_roles_home'] = team_roles_home
        df_events['team_roles_away'] = team_roles_away

        current_dict = {'current_role': [], 'current_position': []}
        current_role_position_alg()

        df_events.sort_values(by=['event_timestamp_long', 'index'], inplace = True)

        pass_receiver = []
        receiver_role = []
        receiver_position = []
        pass_with_shot = []
        pass_receiver_alg()
        df_events['pass_receiver'] = pass_receiver
        df_events['receiver_role'] = receiver_role
        df_events['receiver_position'] = receiver_position
        df_events['pass_with_shot'] = pass_with_shot

        open_play = []
        open_play_alg()
        df_events['open_play'] = open_play

        home_team_temp_score = []
        away_team_temp_score = []
        temp_score_alg()
        df_events['home_team_temp_score'] = home_team_temp_score
        df_events['away_team_temp_score'] = away_team_temp_score
        df_events['home_team_temp_score'].fillna(method='ffill', inplace=True)
        df_events['away_team_temp_score'].fillna(method='ffill', inplace=True)

        home_shootout_temp_score = []
        away_shootout_temp_score = []
        shootout_temp_score_alg()    
        df_events['home_shootout_temp_score'] = home_shootout_temp_score
        df_events['away_shootout_temp_score'] = away_shootout_temp_score
        df_events['home_shootout_score'] = df_events['home_shootout_temp_score'].max()
        df_events['away_shootout_score'] = df_events['away_shootout_temp_score'].max()

        for column in columns_to_ensure:
                if column not in df_events.columns:
                        df_events[column] = None

        event_contestantid = df_events['event_contestantid']
        partial_columns_to_ensure_home = columns_to_ensure[1:].copy()
        partial_columns_to_ensure_away = [i.replace('home', 'awarz').replace('away', 'home').replace('awarz', 'away') for i in partial_columns_to_ensure_home] 

        variables_dict = {
        'opponent_id' : [],
        'team_name' : [],
        'opponent_name' : [],
        'team_score' : [],
        'opponent_score' : [],
        'team_temp_score' : [],
        'opponent_temp_score' : [],
        'team_shootout_score' : [],
        'opponent_shootout_score' : [],
        'team_shootout_temp_score' : [],
        'opponent_shootout_temp_score' : [],
        'team_formation' : [],
        'opponent_formation' : [],
        'team_module' : [],
        'opponent_module' : [],
        'involved_team_on_field' : [],
        'involved_opponent_on_field' : [],
        'involved_team_substitutes' : [],
        'involved_opponent_substitutes' : [],
        'team_roles' : [],
        'opponent_roles' : [],
        'team_captain' : [],
        'opponent_captain' : [],
        'team_kit' : [],
        'opponent_kit' : [],
        'team_player_formation_on_field' : [],
        'opponent_player_formation_on_field' : [],
        'team_player_formation_substitutes' : [],
        'opponent_player_formation_substitutes' : [],
        'team_jersey_numbers_on_field' : [],
        'opponent_jersey_numbers_on_field' : [],
        'team_jersey_numbers_substitutes' : [],
        'opponent_jersey_numbers_substitutes' : []}

        for index in range(len(event_contestantid)):
                if event_contestantid[index] == df_events['contestant_id_home'][index]:
                        ref_col = partial_columns_to_ensure_home.copy()
                elif event_contestantid[index] == df_events['contestant_id_away'][index]:
                        ref_col = partial_columns_to_ensure_away.copy()

                for other_index, i in enumerate(variables_dict.keys()):
                        variables_dict[i].append(df_events[ref_col[other_index]][index])

        for i in variables_dict.keys():
                df_events[i] = variables_dict[i].copy()

        df_events.rename(columns={'event_timemin' : 'minute',
                                'event_timesec': 'sec',
                                'current_role' : 'current_playing_position',
                                'team_roles' : 'team_playing_positions',
                                'opponent_roles' : 'opponent_playing_positions',
                                'contestant_id_home': 'home_team_id',
                                'contestant_id_away': 'away_team_id',
                                'scorehome': 'home_score',
                                'scoreaway': 'away_score',
                                'event_id': 'id',
                                'event_eventid': 'event_id',
                                'event_typeid': 'type_id',
                                'event_contestantid': 'team_id',
                                'event_periodid': 'period_id',
                                'event_x': 'x',
                                'event_y': 'y',
                                'event_outcome': 'outcome',
                                'event_sequenceid': 'sequence_id',
                                'event_possessionid': 'possession_id',
                                'event_timestamp': 'timestamp',
                                'event_type': 'type'
                                }, inplace=True)

        for i in ['event_timestamp_long', 'version']:
                if i in df_events.columns:
                        df_events = df_events.drop(i, axis=1)

        missing_columns = [col for col in columns_to_check if col not in df_events.columns]
        present_columns = [col for col in columns_to_check if col in df_events.columns]

        df_events = df_events[present_columns + 
                        [col for col in df_events.columns if col not in present_columns]]

        df_events = df_events.loc[:,~df_events.columns.duplicated()]

        for col in df_events.columns:
                if str(type(df_events[col])) != "<class 'pandas.core.frame.DataFrame'>":
                        if df_events[col].dtype == object:
                                try:
                                        df_events[col] = pd.to_numeric(df_events[col], errors='ignore')
                                except ValueError:
                                        pass
        float_columns = df_events.select_dtypes(include=[float]).columns
        for col in float_columns:
                df_events[col] = df_events[col].fillna(0)

        for column in df_events.columns:
                if np.issubdtype(df_events[column].dtype, np.number):
                    df_events[column] = df_events[column].fillna(0)
                if any(isinstance(item, list) for item in df_events[column]):
                    df_events[column] = df_events[column].apply(lambda x: str(x) if isinstance(x, list) else x)
            
        df_events.replace(to_replace = '', value = None, inplace = True)

        for i in ['coach_types_value', 'involved_value']:            
                if i in df_events.columns:
                        df_events[i] = df_events[i].astype(str)

        df_events[list_int_col] = df_events[list_int_col].astype('int64')

        rome_timezone = pytz.timezone('Europe/Rome')
        df_events['glue_date'] = datetime.now(rome_timezone)+ timedelta(hours=1)
        df_events['code_version'] = '2024-05-27 v1'
                
        df_events.reset_index(drop=True, inplace=True)

        season_opid = int(float(df_events['season_opid'].unique()[0]))
        competition_opid = int(float(df_events['competition_opid'].unique()[0]))
        game_opid = df_events['game_opid'].unique()[0]
        game_id = df_events['game_id'].unique()[0]

        filename = f"{prefix_aws}{season_opid}/srml-{competition_opid}-{season_opid}-{game_opid}-{game_id}-{name_aws}.parquet"
        # put_log_in_events(LOGGROUPNAME, logStreamName, f"[{round((conta_files+1)/len(query_execution_df)*100, 2)}%] [{conta_files+1}/{len(query_execution_df)}], Item = {filename}")
        S3_RESOURCE.Bucket(DESTINATION_BUCKET_GOLD_NAME).put_object(Key=filename,Body=df_events.to_parquet())

put_log_in_events(LOGGROUPNAME, logStreamName, "Fine esecuzione job")