# !python -m pip install tqdm
import requests
import pandas as pd
from utilities.SDAPI_useful_functions import *
from datetime import date, timedelta, datetime
import pandasql as psql
def token_requests(auth_url, headers_token_request, body):

    # Make the POST request to obtain the access token
    response = requests.post(auth_url, headers=headers_token_request, data=body)
    
    # Check the response status code
    if response.status_code == 200:
        # Request was successful
        token_data = response.json()
        access_token = token_data.get("access_token")
        return access_token
    else:
        # Request failed
        print("Request failed with status code:", response.status_code)
        print("Response content:", response.text)
        return [response.status_code, response.text]

def api_requests(endpoint ,access_token):
    headers_data_request = common_header.copy()
    headers_data_request["Authorization"] = f"Bearer {access_token}"

    request_result_json = requests.get(endpoint, headers=headers_data_request).json()
    return request_result_json

def list_of_date_from_today_to_origin(today_string):
    # Specify your origin date
    today = datetime.strptime(today_string, '%Y-%m-%d').date()  # Replace with your desired origin date

    origin_date = today - timedelta(days=3)
    current_date = origin_date
    date_list = []

    while current_date <= today:
        date_list.append(current_date.strftime("%Y-%m-%d"))  # Convert date to string
        current_date += timedelta(days=1)
    
    return date_list

def convert_to_tuple(lst):
    return tuple(lst)
# Global variable definition

destination_bucket_name = 'thefootballsquad'

prefix = 'wellbeing/'

club_id = 1001164

# Define your appname and apikey
appname = "football"


# Define common headers and path of the two requests
common_header = {"appName": appname,
                "apiKey": APIKEY_THEFOOTBALLSQUAD
                }
common_path = "https://api.thesportsoffice.com/api/External"

# Define the authentication endpoint URL
auth_url = f"{common_path}/OAuth2/Token"  # Replace with your actual authentication endpoint


# Define the headers including the desired Content-Type
headers_token_request = common_header.copy()
headers_token_request["Content-Type"] = "application/x-www-form-urlencoded"  # Adjust content type as needed

body = {
        'username': 'apiuser.women',
        'password': PWD_THEFOOTBALLSQUAD,
        'client_id': 'fc_inter_milan_external_api',
        'grant_type': 'password'
    }

access_token = token_requests(auth_url, headers_token_request, body)
result_list = []

for i in [1002633, 1002634, 1002635, 1002636]:
    endpoint_player_list = f"{common_path}/Clubs/{club_id}/Teams/{i}/Players"
    request_result_json_player_list = api_requests(endpoint_player_list, access_token)
    result_list.extend(request_result_json_player_list)

player_list_df = pd.DataFrame(result_list)
player_list_df = player_list_df[['ClubId', 'ClubName', 'Teams', 'Id', 'Name']]
player_list_df['Teams'] = player_list_df['Teams'].apply(convert_to_tuple)
player_list_df = player_list_df.explode('Teams')
player_list_df = player_list_df.drop_duplicates()
player_list_df = player_list_df.rename(columns={'Id': 'PlayerId', 'Teams': 'TeamId', 'Name':'PlayerName'})
player_list_df['PlayerName'] = player_list_df['PlayerName'].str.strip(' ')
#Mi serve solo il TeamId e TeamName
endpoint_survey_list = f"{common_path}/Surveys"
request_result_json = api_requests(endpoint_survey_list, access_token)
team_list_df = pd.DataFrame(request_result_json)
team_list_df = team_list_df[['TeamId', 'TeamName']].drop_duplicates()
player_list_df_complete = player_list_df.merge(team_list_df, on='TeamId', how='inner')
today_string = date.today().strftime("%Y-%m-%d")
list_of_date = list_of_date_from_today_to_origin(today_string)

for date_string in list_of_date:
    print(date_string)
    answer_df_list = []
    single_club_answer_df = pd.DataFrame()  # Initialize the DataFrame
    conta = 1
    day_after = (datetime.strptime(date_string, '%Y-%m-%d').date() + timedelta(days=1)).strftime("%Y-%m-%d")
    while True:  # Use a while loop to continue until there is no more data
        #filter with OData
        endpoint_survey_answer = f"""{common_path}/Clubs/{club_id}/Surveys/1000426/SurveyAnswers?$filter=
                                        (DateAnswered ge {date_string}T00:00:00Z and DateAnswered lt {day_after}T00:00:00Z)
                                        &$orderby=Id desc
                                        &$top={conta*100}&$skip={(conta-1)*100}"""
        request_result_json_answer = api_requests(endpoint_survey_answer, access_token)
        if not request_result_json_answer:  # Check if the result is empty
            #print(endpoint_survey_answer)
            break  # Exit the loop if there's no more data
        
        single_club_answer_df = pd.DataFrame(request_result_json_answer)
        #print(single_club_answer_df)
        #single_club_answer_df['SurveyId'] = i
        answer_df_list.append(single_club_answer_df)
        conta += 1
        #print(endpoint_survey_answer)

    answer_df = pd.concat(answer_df_list, axis=0)
    answer_df = answer_df.drop_duplicates()
    answer_df['PlayerName'] = answer_df['PlayerName'].str.strip(' ')

    final_survey_woman_df = answer_df.merge(player_list_df_complete, on=['ClubId','PlayerId', 'PlayerName'], how='inner')
    final_survey_woman_df = final_survey_woman_df[['ClubId', 'ClubName', 'TeamId', 'TeamName', 'PlayerId', 'PlayerName', 'QuestionId', 'Question', 'Answer', 'DateAnswered']]
    final_survey_woman_df.sort_values(by=['DateAnswered', 'PlayerId'], ascending=False, inplace=True)
    final_survey_woman_df['Answer'] = final_survey_woman_df['Answer'].str.strip(' ').replace({'si': 0, 'no': -1}).astype(int)
    final_survey_woman_df['QuestionId'] = final_survey_woman_df['QuestionId'].astype(str)
    final_survey_woman_df['TeamId'] = final_survey_woman_df['TeamId'].astype(int)

    pysqldf = lambda q: psql.sqldf(q, globals())

    #common_path_query = 

    # Write a SQL query
    query3 = """SELECT 
                    ClubId,
                    ClubName,
                    TeamId,
                    TeamName,
                    PlayerId,
                    PlayerName,
                    'idx_1' as QuestionId,
                    'Indice benessere generale' as Question,
                    SUBSTR(DateAnswered, 1, 10) as DateAnswered,
                    sum(Answer) as Answer
            FROM final_survey_woman_df
            WHERE QuestionId in (1000645,
                                1001062,
                                1001063,
                                1001064,
                                1000648,
                                1000649,
                                1000650)
            GROUP BY 1,2,3,4,5,6,7,8,9
            UNION ALL
            SELECT 
                    ClubId,
                    ClubName,
                    TeamId,
                    TeamName,
                    PlayerId,
                    PlayerName,
                    'idx_2' as QuestionId,
                    'Indice carico mentale' as Question,
                    SUBSTR(DateAnswered, 1, 10) as DateAnswered,
                    sum(Answer) as Answer
            FROM final_survey_woman_df
            WHERE QuestionId in (1000645,
                                1001063,
                                1001064)
            GROUP BY 1,2,3,4,5,6,7,8,9
            ORDER BY DateAnswered desc, PlayerName"""

    indexes_df = pysqldf(query3)
    indexes_df['DateAnswered'] = indexes_df['DateAnswered'] + 'T23:59:59'
    indexes_df = indexes_df[['ClubId', 'ClubName', 'TeamId', 'TeamName', 'PlayerId', 'PlayerName', 'QuestionId', 'Question', 'Answer', 'DateAnswered']]

    wellbeing_long_df = pd.concat([final_survey_woman_df, indexes_df])
    wellbeing_long_df['DayAnswered'] = wellbeing_long_df['DateAnswered'].str.split('T', expand=True)[0]

    filename = 'final_survey_woman_df'
    S3_RESOURCE.Bucket(destination_bucket_name).put_object(Key=f"{prefix}{filename}_{date_string.replace('-', '')}.parquet",Body=wellbeing_long_df.to_parquet())