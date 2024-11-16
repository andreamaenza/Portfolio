from utilities.SDAPI_useful_functions import *

name_aws = 'match_reference'
prefix = f'SDAPI/MAR_{name_aws}/'

today = datetime.now()
formatted_today = today.strftime('%Y%m%d')
response = S3_CLIENT.get_object(Bucket=DESTINATION_BUCKET_RAW_NAME, Key=f"{prefix}matches_log/to_be_updated_matches_{formatted_today}.txt")
        
# Read the contents of the file
contents = response['Body'].read().decode('utf-8')
mar_to_be_write = pd.DataFrame({'game_id': contents.split('\n'), 'update_date':today})
filename = f"{prefix}srml-MAR-{name_aws}-{formatted_today}.parquet"
S3_RESOURCE.Bucket(DESTINATION_BUCKET_GOLD_NAME).put_object(Key=filename,Body=mar_to_be_write.to_parquet())