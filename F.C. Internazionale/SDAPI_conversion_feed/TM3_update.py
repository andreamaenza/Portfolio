from utilities.SDAPI_useful_functions import *
from datetime import timedelta
from io import StringIO

logStreamName = "TM3-update_logs"

put_log_in_events(LOGGROUPNAME, logStreamName, "Inizio esecuzione job")

name_aws                     = 'squads'
prefix                       = f'SDAPI/TM3_{name_aws}/'
to_be_updated_file_location  = 'SDAPI/TM3_filename_to_be_updated_gold.txt' # da caricare manualmente il file vuoto prima di eseguire 

# TM3 Mapping table queries (teams and competition)
TM3_query_team = """
                    SELECT
                        m.sdapi_id AS team_sdapi_id, 
                        m.opta_id AS team_opta_id  
                    FROM opta.mappings as m
                    WHERE m.entity_type = 'contestant'; 
                 """

TM3_query_comp = """
                    SELECT
                        m.sdapi_id AS comp_sdapi_id,
                        m.opta_id AS comp_opta_id  
                    FROM opta.mappings as m
                    WHERE m.entity_type = 'competition'; 
                 """

TM3_team_mappings_df = from_query_to_df(TM3_query_team, DATABASE, OUTPUT_LOCATION)
TM3_comp_mappings_df = from_query_to_df(TM3_query_comp, DATABASE, OUTPUT_LOCATION)

# Extract for each .xml file to save as .parquet file the TM3 feed data
response_filename           = S3_CLIENT.get_object(Bucket = DESTINATION_BUCKET_RAW_NAME, Key = to_be_updated_file_location)
filename_to_be_updated_gold = response_filename['Body'].read().decode('utf-8')
last_files                  = filename_to_be_updated_gold.strip('\n').split('\n')
decremental_last_files      = last_files.copy()


for conta_files, key in enumerate(last_files):
    filename  = key.replace(".xml", ".parquet")
    put_log_in_events(LOGGROUPNAME, logStreamName, f"[{round((conta_files + 1)/len(last_files) * 100, 2)}%] [{conta_files + 1}/{len(last_files)}], Item = {filename}")
  
    source    = {'Bucket': DESTINATION_BUCKET_RAW_NAME, 'Key': key}
    object    = S3_CLIENT.get_object(**source)
    feed_text = object['Body'].read().decode('utf-8')
    tree      = ET.ElementTree(ET.fromstring(feed_text))
    root      = tree.getroot()

    if root[0].tag != None:
        squads_df = pd.read_xml(StringIO(feed_text))        

        players_col = []
        for child in root:
            players_col.append([t.attrib['id'] for t in child.findall("./")])

        squads_df = (squads_df.assign(person = players_col)
                     ).rename(columns = {'person': 'person_id'})

        TM3_mapped_df = (squads_df.merge(TM3_team_mappings_df, left_on = 'contestantId', right_on = 'team_sdapi_id', how = 'inner'
                                ).merge(TM3_comp_mappings_df, left_on = 'competitionId', right_on = 'comp_sdapi_id', how = 'inner')
                                ).drop(columns = ['team_sdapi_id', 'comp_sdapi_id'])

        TM3_mapped_df = TM3_mapped_df[['contestantId', 'team_opta_id', 'contestantName',
                                        'contestantShortName', 'contestantClubName', 'contestantCode',
                                        'tournamentCalendarId', 'tournamentCalendarStartDate', 'tournamentCalendarEndDate',
                                        'competitionName', 'competitionId', 'comp_opta_id', 'venueName', 'venueId', 'person_id']]
        TM3_mapped_df = TM3_mapped_df.rename(columns = {label: 'squad_' + label for label in TM3_mapped_df.columns if label not in ['team_opta_id', 'comp_opta_id']}
                                             ).rename(columns = {'team_opta_id' : 'team_opid', 'comp_opta_id' : 'competition_opid'})
                            
        rome_timezone                 = pytz.timezone('Europe/Rome')
        TM3_mapped_df['glue_date']    = datetime.now(rome_timezone) + timedelta(hours = 1)
        TM3_mapped_df['code_version'] = '2024-07-25 v1'

        # print_and_display(TM3_mapped_df, True)
        
    S3_RESOURCE.Bucket(DESTINATION_BUCKET_GOLD_NAME).put_object(Key = filename, Body = TM3_mapped_df.to_parquet())
    decremental_last_files.remove(key)
    S3_RESOURCE.Bucket(DESTINATION_BUCKET_RAW_NAME).put_object(Key = to_be_updated_file_location, Body='\n'.join(decremental_last_files))

put_log_in_events(LOGGROUPNAME, logStreamName, "Fine esecuzione job")