from utilities.SDAPI_useful_functions import *
from datetime import timedelta

name_aws = 'match_reference'
prefix = f'SDAPI/MAR_{name_aws}/'

filename = f"{prefix}srml-MAR-{name_aws}.xml"

dlt = datetime.now() - timedelta(hours=1) - timedelta(hours=30)
formatted_dlt = dlt.strftime('%Y-%m-%dT%H:%M:%SZ')

function_read_results_mappings_fixture = pagination_function(feed = 'MAR_update', dlt = formatted_dlt, all_pages = True)
feed_text = function_read_results_mappings_fixture[1]

S3_RESOURCE.Bucket(DESTINATION_BUCKET_RAW_NAME).put_object(Key=filename,Body=feed_text)