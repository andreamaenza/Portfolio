import re
from utilities.SDAPI_useful_functions import *

logStreamName = "TM3-raw-ingestion_logs"

put_log_in_events(LOGGROUPNAME, logStreamName, "Inizio esecuzione job")

name_aws                    = 'squads'
prefix                      = f'SDAPI/TM3_{name_aws}/'
to_be_updated_file_location = 'SDAPI/TM3_filename_to_be_updated_gold.txt'

# MA0 query for tournament calendar ids retrieval
today = datetime.now()
where = ''

if today.weekday() != 0: # giorno diverso da lunedì
    where = "\n\t\t" + "WHERE tournamentCalendar_season_opId >= 2023"

sql_query = f"""
                SELECT
                    c.tournamentcalendar_id,
                    c.tournamentCalendar_season_opId,
                    COALESCE(competition_opId, -1) AS competition_opId
                FROM opta.ma0_competition AS c{where}
                ORDER BY c.tournamentCalendar_season_opId, c.competition_opId
                LIMIT 5; 
            """
available_competition_df = from_query_to_df(sql_query, DATABASE, OUTPUT_LOCATION)

print_and_display(available_competition_df, True)

# Iter for each available competitions tournament calendar id to get each TM3 feed
response_filename = S3_CLIENT.get_object(Bucket=DESTINATION_BUCKET_RAW_NAME, Key = to_be_updated_file_location)
filename_to_be_updated_gold = response_filename['Body'].read().decode('utf-8')

for tnm_conta, row in available_competition_df.iterrows():
    comp_id  = str(int(float(row['competition_opId'])))
    seas_id  = str(int(float(row['tournamentCalendar_season_opId'])))
    filename = f"{prefix}{seas_id}/srml-{comp_id}-{seas_id}-{name_aws}.xml"
    print(filename)
    put_log_in_events(LOGGROUPNAME, logStreamName, f"[{round((tnm_conta + 1)/len(available_competition_df) * 100, 2)}%] [{tnm_conta + 1}/{len(available_competition_df)}], Item = {filename}")

    root_TM3  = pagination_function(feed = 'TM3', tournament_id = row['tournamentcalendar_id'], pgSz = 1000, all_pages = True)
    tree      = root_TM3[0]
    feed_text = root_TM3[1]
    check_el  = root_TM3[2]

    to_be_updated_flag = False
    if check_el in feed_text:
        print(check_el + ' ' + feed_text)
        try:
            response = S3_CLIENT.get_object(Bucket = DESTINATION_BUCKET_RAW_NAME, Key = filename)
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

S3_RESOURCE.Bucket(DESTINATION_BUCKET_RAW_NAME).put_object(Key = to_be_updated_file_location, Body = filename_to_be_updated_gold.strip('\n'))
put_log_in_events(LOGGROUPNAME, logStreamName, "Fine esecuzione job")