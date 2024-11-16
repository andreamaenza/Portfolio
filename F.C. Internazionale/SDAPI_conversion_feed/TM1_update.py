from utilities.SDAPI_useful_functions import *
from datetime import timedelta
from io import StringIO

logStreamName = "TM1-update_logs"

put_log_in_events(LOGGROUPNAME, logStreamName, "Inizio esecuzione job")

name_aws                     = 'teams'
prefix                       = f'SDAPI/TM1_{name_aws}/'
to_be_updated_file_location  = 'SDAPI/TM1_filename_to_be_updated_gold.txt' # da caricare manualmente il file vuoto prima di eseguire 

# TM1 Mapping table queries (just teams)
TM1_query_team  = """
                     SELECT m.sdapi_id, m.opta_id 
                     FROM opta.mappings as m
                     WHERE m.entity_type = 'contestant'; 
                  """

TM1_mappings_df = from_query_to_df(TM1_query_team, DATABASE, OUTPUT_LOCATION)

# Extract for each .xml file to save as .parquet file the TM1 feed data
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

    if root[0].tag != None: # TODO da rivedere
        teams_df = pd.read_xml(StringIO(feed_text))
 
        TM1_mapped_df = (teams_df.merge(TM1_mappings_df, left_on = 'id', right_on = 'sdapi_id', how = 'inner')).drop(columns = 'sdapi_id')
        # TM1_mapped_df = TM1_mapped_df[['id', 'opta_id', 'name', 'shortName', 'officialName', 'country', 'countryId', 'city', 'addressZip', 'postalAddress', 'founded']]
        TM1_mapped_df = TM1_mapped_df.rename(columns = {label: 'team_' + label for label in TM1_mapped_df.columns}
                                            ).rename(columns = {'team_opta_id' : 'team_opid'})
        
        rome_timezone                 = pytz.timezone('Europe/Rome')
        TM1_mapped_df['glue_date']    = datetime.now(rome_timezone) + timedelta(hours = 1)
        TM1_mapped_df['code_version'] = '2024-07-25 v1'

        print_and_display(TM1_mapped_df, True)
        
    S3_RESOURCE.Bucket(DESTINATION_BUCKET_GOLD_NAME).put_object(Key = filename, Body = TM1_mapped_df.to_parquet())
    decremental_last_files.remove(key)
    S3_RESOURCE.Bucket(DESTINATION_BUCKET_RAW_NAME).put_object(Key = to_be_updated_file_location, Body='\n'.join(decremental_last_files))

put_log_in_events(LOGGROUPNAME, logStreamName, "Fine esecuzione job")