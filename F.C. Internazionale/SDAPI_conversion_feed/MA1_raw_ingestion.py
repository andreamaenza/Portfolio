from utilities.SDAPI_useful_functions import *
import re
import yaml

logStreamName = "MA1-raw-ingestion_logs"

put_log_in_events(LOGGROUPNAME, logStreamName, "Inizio esecuzione job")

name_aws = 'fixtures'
prefix = f'SDAPI/MA1_{name_aws}/'
to_be_updated_file_location = 'SDAPI/MA1_filename_to_be_updated_gold.txt'

today = datetime.now()
where_condition = ''

if today.weekday() != 0: #different from monday
    where_condition = "\n\t\t" + "WHERE tournamentCalendar_season_opId >= 2023"

sql_query = f"""
                SELECT
                    tournamentcalendar_id,
                    tournamentCalendar_season_opId,
                    COALESCE(competition_opId, -1) AS competition_opId
                FROM opta.ma0_competition{where_condition}
                ORDER BY tournamentCalendar_season_opId, competition_opId;
            """

query_execution_df = from_query_to_df(sql_query, DATABASE, OUTPUT_LOCATION)

response_filename = S3_CLIENT.get_object(Bucket=DESTINATION_BUCKET_RAW_NAME, Key = to_be_updated_file_location)
filename_to_be_updated_gold = response_filename['Body'].read().decode('utf-8')

for tnm_conta, row in query_execution_df.iterrows():
    
    comp_id = str(int(float(row['competition_opId'])))
    seas_id = str(int(float(row['tournamentCalendar_season_opId'])))
    filename = f"{prefix}{seas_id}/srml-{comp_id}-{seas_id}-{name_aws}.xml"
    put_log_in_events(LOGGROUPNAME, logStreamName, f"[{round((tnm_conta+1)/len(query_execution_df)*100, 2)}%] [{tnm_conta+1}/{len(query_execution_df)}], Item = {filename}")

    function_read_results_mappings_fixture = pagination_function(feed = 'MA1_update', pgSz = 1000, tournament_id=row['tournamentcalendar_id'], all_pages = True)
    tree = function_read_results_mappings_fixture[0]
    feed_text = function_read_results_mappings_fixture[1]

    to_be_updated_flag = False
    if '<match>' in feed_text:
        try:
            response = S3_CLIENT.get_object(Bucket=DESTINATION_BUCKET_RAW_NAME, Key=filename)
            xml_contents = response['Body'].read().decode('utf-8')
            regex_pattern = r'lastUpdated="[^"]*"'
            xml_contents_modified = re.sub(regex_pattern, '', xml_contents)
            feed_text_modified = re.sub(regex_pattern, '', feed_text)
            if xml_contents_modified != feed_text_modified:
                to_be_updated_flag = True
        except ClientError as e:
            if e.response['Error']['Code']  == 'NoSuchKey':
                to_be_updated_flag = True
        
        if to_be_updated_flag:
            S3_RESOURCE.Bucket(DESTINATION_BUCKET_RAW_NAME).put_object(Key=filename,Body=feed_text)
            filename_to_be_updated_gold += filename + '\n'

    put_log_in_events(LOGGROUPNAME, logStreamName, f"To be updated: {to_be_updated_flag}")

S3_RESOURCE.Bucket(DESTINATION_BUCKET_RAW_NAME).put_object(Key=to_be_updated_file_location, Body=filename_to_be_updated_gold.strip('\n'))
put_log_in_events(LOGGROUPNAME, logStreamName, "Fine esecuzione job")