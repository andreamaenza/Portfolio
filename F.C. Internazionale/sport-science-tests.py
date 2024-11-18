import pandas as pd
from datetime import timedelta
from io import BytesIO
from utilities.SDAPI_useful_functions import *

lista_error = ['Manca il nome test', 
               'Nome test fuori elenco', 
               'Manca la data', 
               'Manca la squadra', 
               'Nome squadra fuori elenco', 
               'Presenza di colonna unnamed',
               'Esiste almeno un player name mancante',
               "Esiste almeno un player name uguale a 'PLAYER ID'",
               'Esiste almeno un player id mancante'
               ]
lista_tests = ['CSA', 'HIT', 'HOP', 'MOGNONI', 'REV', 'YOYO']
lista_squadre = ['FT', 'WFT'] + [f'U{i}' for i in range(15, 20)] + [f'U{i}W' for i in [17, 19]]

bucket_name = 'sport-science-tests'
folder = 'upload/upload-test-livello-1/'

sender_email = 'andrea.maenza@inter.it'
recipient_email = ['andrea.maenza@inter.it',
                    'giovanni.marchese@inter.it',
                    'luigi.zizzo@inter.it']

# Function to send email
def send_email(subject, body, sender_email, recipient_email):
    SES_CLIENT.send_email(
        Source=sender_email,
        Destination={'ToAddresses': recipient_email},
        Message={
            'Subject': {'Data': subject},
            'Body': {'Html': {'Data': body}}
        }
    )

# Get the Excel file object from S3
response = S3_CLIENT.list_objects_v2(Bucket=bucket_name, Prefix = folder)

if 'Contents' in response:
    for obj in response['Contents']:
        final = pd.DataFrame()
        error_type = -1
        file_key = obj['Key']
        
        if file_key.endswith('.xlsx'):
            file_obj = S3_CLIENT.get_object(Bucket=bucket_name, Key=file_key)
            corp = file_obj['Body'].read()
            body_bytes = BytesIO(corp)
            df_keys = pd.read_excel(body_bytes, 
                                        sheet_name='Data', 
                                        usecols=list(range(0,3)), 
                                        nrows=2, 
                                        names=['test', 'data', 'team'], 
                                        engine='openpyxl')
            try:
                df_keys['test'] = df_keys['test'].str.upper()
                df_keys['data'] = pd.to_datetime(df_keys['data'])

                if df_keys['test'].unique()[0] not in lista_tests:
                    error_type = 1
                elif pd.isna(df_keys['data'].unique()[0]):
                    error_type = 2
                elif pd.isna(df_keys['team'].unique()[0]):
                    error_type = 3
                elif df_keys['team'].unique()[0] not in lista_squadre:
                    error_type = 4

                df_tests = pd.read_excel(body_bytes,
                                        sheet_name='Data',
                                        skiprows = 3,
                                        engine='openpyxl')
            
                df_tests.columns = [i.lower().replace(' ', '_') for i in df_tests.columns]
                df_tests['id'] = df_tests['name'].str.split(' - ').str.get(1)
                df_tests['name'] = df_tests['name'].str.split(' - ').str.get(0)
                col_c = df_tests.pop('id')
                df_tests.insert(1, 'id', col_c)
                
                final = pd.concat([pd.concat([df_keys] * len(df_tests), ignore_index=True), df_tests], axis=1)

                if any(col.lower().startswith('unnamed') for col in final.columns):
                    error_type = 5
                elif final.isna().any()['name']:
                    error_type = 6
                elif (final['name'].str.upper() == 'PLAYER ID').any():
                    error_type = 7
                elif final.isna().any()['id']:
                    error_type = 8
            except AttributeError:
                error_type = 0

            if error_type == -1:
                rome_timezone = pytz.timezone('Europe/Rome')
                final['glue_date'] = datetime.now(rome_timezone)+ timedelta(hours=1)
                final['code_version'] = '2024-06-11 v1'
                final['file_name'] = file_key
                filename = f"sport-science-parquet/parquet-test-livello-1/{file_key.split('/')[-1].replace('.xlsx', '.parquet')}"
                S3_RESOURCE.Bucket(bucket_name).put_object(Key=filename,Body=final.to_parquet())
            else:
                error_df = pd.DataFrame({'File': [f"sport-science-tests/{file_key}"], 
                                        'Status': ['KO'], 
                                        'Error Message': [lista_error[error_type]]})
                def color_cells(val):
                    return 'background-color: #ff9999'

                styled_df = error_df.style.hide_index().applymap(color_cells)
                html_table = styled_df.to_html(index=False)  # Set index=False if you don't want the DataFrame's index in the table
                html_table = html_table.replace('<table', "<table border = '1'")
                subject = '[ERROR] SPORT SCIENCE TEST Daily Import'
                body = f"<p>Buongiorno,<br><br>il seguente job di sport science test è andato in errore:</p>{html_table}<br>Cordiali saluti,<br>Andrea"
                send_email(subject, body, sender_email, recipient_email)
                break