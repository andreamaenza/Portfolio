import pandas as pd
from IPython.display import display
from lxml import etree as ET
import requests
from datetime import date
import numpy as np
from datetime import datetime, timedelta
import pytz
from time import time, localtime, strftime
from typing import List, Generator, Any, Dict, Union, Tuple, Optional
from xml.etree.ElementTree import Element
import boto3
import hashlib
import re
import json
import yaml
from botocore.exceptions import ClientError

# ------ CONSTANTS ---------

# YAML file passwords
yaml_file = 'config.yaml'
with open(yaml_file, 'r') as file:
    pwd_data = yaml.safe_load(file)

# AWS credentials and region configuration
AWS_ACCESS_KEY_ID = pwd_data.get("AWS_ACCESS_KEY_ID", None)
AWS_SECRET_ACCESS_KEY = pwd_data.get("AWS_SECRET_ACCESS_KEY", None)
REGION_NAME = pwd_data.get("REGION_NAME", None)
SECRET = pwd_data.get("SECRET", None)
APIKEY_THEFOOTBALLSQUAD = pwd_data.get("APIKEY_THEFOOTBALLSQUAD", None)
PWD_THEFOOTBALLSQUAD = pwd_data.get("PWD_THEFOOTBALLSQUAD", None)
DATABASE = 'opta'
OUTPUT_LOCATION = 's3://fcintermilano-athena-results/'
DESTINATION_BUCKET_RAW_NAME = 'opta-data-raw'
DESTINATION_BUCKET_GOLD_NAME = 'opta-data-gold'
LOGGROUPNAME = "/aws-glue/python-jobs/output"

# Helper Functions

def create_boto3_client(service_name: str):
    """
    Helper function to create a boto3 client for a specified service.
    """
    return boto3.client(
        service_name,
        aws_access_key_id=AWS_ACCESS_KEY_ID,
        aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
        region_name=REGION_NAME
    )

def create_boto3_resource(service_name: str):
    """
    Helper function to create a boto3 resource for a specified service.
    """
    return boto3.resource(
        service_name,
        aws_access_key_id=AWS_ACCESS_KEY_ID,
        aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
        region_name=REGION_NAME
    )

# Initialize clients and resources
LOGS_CLIENT = create_boto3_client('logs')
ATHENA_CLIENT = create_boto3_client('athena')
S3_CLIENT = create_boto3_client('s3')
S3_RESOURCE = create_boto3_resource('s3')
SES_CLIENT = create_boto3_client('ses')

BASE_PATH = "https://api.performfeeds.com/soccerdata"

# ------- SMALL FUNCTIONS PORTFOLIO --------------

def obtain_batches(data_list: List[Any], batch_size: int = 50) -> Generator[List[Any], None, None]:
    """
    Splits a list into smaller sublists (batches) of a specified size.

    Parameters:
        data_list (List[Any]): The input list to be divided into batches.
        batch_size (int): The maximum number of elements per batch. Defaults to 50.

    Returns:
        Generator: A generator yielding sublists of `data_list` 
        with a length up to `batch_size` (the last batch may be smaller).
    
    Example:
        >>> list(obtain_batches([1, 2, 3, 4, 5], batch_size=2))
        [[1, 2], [3, 4], [5]]
    """
    for index in range(0, len(data_list), batch_size):
        yield data_list[index:index + batch_size]

def extract_attribute_function(
    element: Element,
    column_list: List[str],
    support: Union[List[Dict[str, Any]], Dict[str, Dict[str, Any]]],
    contamatch: Union[int, str],
    suffix: str = '',
    attribute_as_suffix: str = '',
    add_in_list: bool = False,
    append: bool = False,
    text: bool = False
) -> None:
    """
    Extracts specified attributes from an XML element, applies optional suffixes, 
    and updates the support structure with the attribute data.

    Parameters:
        element (Element): XML element containing the attributes to extract.
        column_list (List[str]): List of attribute names to extract from the element.
        support (Union[List[Dict[str, Any]], Dict[str, Dict[str, Any]]]): 
            Structure to store extracted attribute values. Can be a list of dictionaries 
            or a dictionary of dictionaries based on `contamatch`.
        contamatch (Union[int, str]): Key or index for updating the `support` structure.
        suffix (str, optional): Suffix to add to each attribute key in the output. Defaults to ''.
        attribute_as_suffix (str, optional): Attribute name to use as a suffix. Defaults to ''.
        add_in_list (bool, optional): If True, adds values to a list for each key in `support`. Defaults to False.
        append (bool, optional): If True, appends `row` as a new entry in `support` (if `support` is a list). Defaults to False.
        text (bool, optional): If True, includes the element's text content in `row`. Defaults to False.

    Returns:
        None: The function modifies `support` in-place.

    Example:
        >>> element = Element('item', attrib={'name': 'example', 'type': 'sample'})
        >>> support = [{}]
        >>> extract_attribute_function(element, ['name', 'type'], support, 0, suffix='_data', append=True)
        >>> print(support)
        [{'item_name_data': 'example', 'item_type_data': 'sample'}]
    """
    
    # Initialize row dictionary to store attributes and suffix based on parameters
    row = {}
    suffixed = suffix or (f"_{element.get(attribute_as_suffix)}" if attribute_as_suffix else '')

    # Process each attribute in the column_list
    for attribute in column_list:
        # Key for the attribute, based on element tag and suffix
        key = f"{element.tag}_{attribute}{suffixed}"
        
        # Update support with the attribute value, using list or single entry
        if add_in_list:
            # Ensure support[contamatch] has a list under the attribute key
            if key in support[contamatch]:
                support[contamatch][key].append(element.get(attribute))
            else:
                support[contamatch][key] = [element.get(attribute)]
        else:
            # Directly assign attribute value to row dictionary
            row[key] = element.get(attribute)
    
    # Optionally include the element's text content in row
    if text:
        row[f"{element.tag}_text{suffixed}"] = element.text
    
    # Update support: either append row or merge into existing structure at contamatch
    if append and isinstance(support, list):
        support.append(row)
    else:
        # Merge row into the existing dictionary at support[contamatch]
        if isinstance(support, dict):
            support[contamatch] = {**support.get(contamatch, {}), **row}

def mappings_function(match_info_list: List[str], feed: str) -> pd.DataFrame:
    """
    Processes mapping information to extract and map data from an XML feed, returning a 
    consolidated DataFrame with the relevant information.

    Parameters:
        match_info_list (List[str]): A list of match IDs to be processed in batches.
        feed (str): Specifies the type of feed ('Mappings_fixture' or 'Mappings_contestant') 
                    to determine which column to add based on entity mappings.

    Returns:
        pd.DataFrame: A DataFrame containing the combined mapping information with columns 
                      for supplier names, entity IDs, and mapping UUIDs.
    """
    
    # Initialize an empty DataFrame to hold concatenated results
    mapping_fixture_df_composed = pd.DataFrame()
    
    # Process match_info_list in batches
    for batch in obtain_batches(match_info_list):
        # Retrieve data from pagination function for the current batch
        function_read_results_mappings_fixture = pagination_function(
            feed=feed, pgSz=1000, id_list=','.join(batch), all_pages=True
        )
        
        # Convert XML to string and parse it into an ElementTree
        base_tree_mappings_fixture = function_read_results_mappings_fixture[0]
        root_mappings_fixture = ET.tostring(base_tree_mappings_fixture, encoding='unicode')
        
        # Initialize an empty DataFrame for mapping data with specified columns
        mapping_fixture_df = pd.DataFrame(columns=['suppliers_name', 'suppliers_entityId', 'mapping_uuid'])
        tree = ET.ElementTree(ET.fromstring(root_mappings_fixture))
        
        # Check for relevant XML tags in the root content
        if '<mapping' in root_mappings_fixture and 'OPTA' in root_mappings_fixture:
            root = tree.getroot()
            support = []
            contamappings = 0
            
            # Parse XML structure to extract attributes and nested tags
            for child in root:
                if child.tag == 'mapping':
                    # Extract UUID from 'mapping' tag
                    extract_attribute_function(
                        element=child, column_list=['uuid'], support=support, contamatch=contamappings, append=True
                    )
                    
                    # Iterate over child elements to find 'suppliers' with name 'OPTA'
                    for lev1 in child:
                        if lev1.tag == 'suppliers':
                            for lev2 in lev1:
                                if lev2.get('name') == 'OPTA':
                                    extract_attribute_function(
                                        element=lev2, column_list=['name', 'entityId'], support=support, contamatch=contamappings
                                    )
                    contamappings += 1
            
            # Convert support data into a DataFrame and select relevant columns
            mapping_fixture_df = pd.DataFrame(support)
            mapping_fixture_df = mapping_fixture_df[['suppliers_name', 'suppliers_entityId', 'mapping_uuid']]
        
        # Insert specific entity ID column based on the feed type
        if feed == 'Mappings_fixture':
            mapping_fixture_df.insert(
                loc=mapping_fixture_df.columns.get_loc('suppliers_entityId') + 1,
                column='suppliers_entityId_games',
                value='g' + mapping_fixture_df['suppliers_entityId']
            )
        elif feed == 'Mappings_contestant':
            mapping_fixture_df.insert(
                loc=mapping_fixture_df.columns.get_loc('suppliers_entityId') + 1,
                column='suppliers_entityId_contestants',
                value='t' + mapping_fixture_df['suppliers_entityId']
            )
        
        # Add mapping UUIDs and merge them into the batch DataFrame
        df_ids_mapping = pd.DataFrame({'mapping_uuid': batch}).reset_index(drop=True)
        mapping_fixture_df = mapping_fixture_df.merge(df_ids_mapping, on='mapping_uuid', how='right')
        
        # Concatenate the batch DataFrame into the composed DataFrame
        mapping_fixture_df_composed = pd.concat([mapping_fixture_df_composed, mapping_fixture_df]).reset_index(drop=True)

    return mapping_fixture_df_composed

def put_log_in_events(log_group_name: str, log_stream_name: str, message: str) -> None:
    """
    Sends a log message to a specified AWS CloudWatch Logs group and stream.

    Parameters:
        log_group_name (str): Name of the CloudWatch Logs group.
        log_stream_name (str): Name of the CloudWatch Logs stream.
        message (str): Log message to be sent.

    Returns:
        None: The function performs the logging action but does not return a value.
    """
    
    # Send log event to CloudWatch Logs
    LOGS_CLIENT.put_log_events(
        logGroupName=log_group_name,
        logStreamName=log_stream_name,
        logEvents=[
            {
                'timestamp': int(round(time() * 1000)),  # Current time in milliseconds
                'message': message
            }
        ]
    )

def current_datetime() -> Tuple[str, int]:
    """
    Retrieves the current date and time in the classic Italian format and the current 
    timestamp in milliseconds since the epoch.

    Returns:
        Tuple: A tuple containing the current date as a string formatted 
        in Italian style (YYYY-MM-DD HH:MM:SS) and the current timestamp in milliseconds.
    
    Example:
        >>> current_datetime()
        ("2024-11-13 15:30:45", 1731613845000)
    """
    
    # Get the current time in milliseconds since the epoch
    milliseconds_since_epoch = int(time() * 1000)

    # Define the date format to be used for the Italian style datetime string
    italian_date_format = "%Y-%m-%d %H:%M:%S"
    
    # Get the current date in the specified Italian format
    current_italian_date = strftime(italian_date_format, localtime())
    
    # Optionally, print the results for verification (can be removed in production)
    print("Current date in Italian format:", current_italian_date)
    print("Current time in milliseconds since the epoch:", milliseconds_since_epoch)
    
    return current_italian_date, milliseconds_since_epoch

def move_columns(df: pd.DataFrame, column_to_move: str, target_position: int) -> pd.DataFrame:
    """
    Moves a specified column to a target position within a DataFrame and returns a new DataFrame 
    with the updated column order.

    Parameters:
        df (pd.DataFrame): The original DataFrame.
        column_to_move (str): The name of the column to be moved.
        target_position (int): The desired position for the specified column (0-based index).

    Returns:
        pd.DataFrame: A new DataFrame with the column moved to the target position.
    
    Example:
        >>> move_columns(df, "column_name", 2)
        Returns a DataFrame where "column_name" is at index 2.
    """
    
    # Get the current column order as a list
    current_columns: List[str] = list(df.columns)
    
    # Remove the specified column from its current position
    current_columns.remove(column_to_move)
    
    # Insert the column at the target position
    current_columns.insert(target_position, column_to_move)
    
    # Reorder the DataFrame columns and return a new DataFrame with the updated order
    new_df: pd.DataFrame = df[current_columns].copy()
    return new_df

def run_athena_query(sql_query: str, database: str, output_location: str) -> Tuple[str, pd.DataFrame]:
    """
    Executes an SQL query in AWS Athena, waits for completion, and retrieves the results in a DataFrame.

    Parameters:
        sql_query (str): The SQL query to execute.
        database (str): The name of the Athena database to use.
        output_location (str): The S3 bucket path to store query results.

    Returns:
        Tuple: A tuple containing:
            - str: The query's final state ('SUCCEEDED', 'FAILED', 'CANCELLED').
            - pd.DataFrame: DataFrame with query results if successful, or empty DataFrame if failed or cancelled.
    """
    
    # Start Athena query execution
    response = ATHENA_CLIENT.start_query_execution(
        QueryString=sql_query,
        QueryExecutionContext={'Database': database},
        ResultConfiguration={'OutputLocation': output_location}
    )

    # Extract query execution ID
    query_execution_id = response['QueryExecutionId']
    lists_of_rows = []  # Holds query result rows
    column_names = []  # Holds column names for DataFrame

    # Poll Athena for query completion
    while True:
        query_status = ATHENA_CLIENT.get_query_execution(QueryExecutionId=query_execution_id)['QueryExecution']['Status']['State']
        if query_status in ['SUCCEEDED', 'FAILED', 'CANCELLED']:
            break
        time.sleep(2)  # Wait before rechecking status
    
    # Process results if the query succeeded
    if query_status == 'SUCCEEDED':
        next_token = None  # Tracks pagination for query results
        
        # Fetch query results page-by-page if necessary
        while True:
            if next_token:
                query_results = ATHENA_CLIENT.get_query_results(QueryExecutionId=query_execution_id, NextToken=next_token)
            else:
                query_results = ATHENA_CLIENT.get_query_results(QueryExecutionId=query_execution_id)
                
                # Extract column names from the first result set metadata only
                if not column_names:
                    column_names = [column['Name'] for column in query_results['ResultSet']['ResultSetMetadata']['ColumnInfo']]
                start_point = 1 if not next_token else 0

            # Process rows in the current page
            for row in query_results['ResultSet']['Rows'][start_point:]:
                values = [field.get('VarCharValue') for field in row['Data']]
                lists_of_rows.append(values)

            # Check if there are more pages to retrieve
            next_token = query_results.get('NextToken')
            if not next_token:
                break

    else:
        print(f"Query failed with status: {query_status}")
    
    # Return the final status and results as a DataFrame
    result_df = pd.DataFrame(lists_of_rows, columns=column_names) if query_status == 'SUCCEEDED' else pd.DataFrame()
    return query_status, result_df

def from_query_to_df(sql_query: str, database: str, output_location: str) -> pd.DataFrame:
    """
    Executes an SQL query on AWS Athena, retrieves the results, and returns them as a DataFrame.

    Parameters:
        sql_query (str): The SQL query to be executed.
        database (str): The Athena database to run the query against.
        output_location (str): The S3 location where the query results will be stored.

    Returns:
        pd.DataFrame: A DataFrame containing the query results. If the query fails or is cancelled, an empty DataFrame is returned.
    
    Example:
        >>> df = from_query_to_df("SELECT * FROM table_name", "my_database", "s3://my-output-location/")
        Returns a DataFrame with the query results.
    """

    # Run the Athena query and retrieve the query status and results DataFrame
    status, query_execution_df = run_athena_query(sql_query, database, output_location)
    
    # Log the status of the query execution
    print(f"Status of the query: {status}")
    
    # Return the DataFrame with the query results
    return query_execution_df

def print_and_display(
    dataframe: pd.DataFrame, 
    should_print: bool = True, 
    header: int = -1, 
    description: Optional[str] = None, 
    spaces_after_df: int = 1
) -> None:
    """
    Conditionally prints a description, displays a DataFrame with an optional header limit,
    and prints the DataFrame's shape, followed by a specified number of blank lines.

    Parameters:
        dataframe (pd.DataFrame): The DataFrame to be displayed.
        should_print (bool): If True, displays the DataFrame and the additional info.
        header (int): Number of rows to display from the top of the DataFrame. 
                      If -1, displays the entire DataFrame.
        description (Optional[str]): An optional description to print before displaying the DataFrame.
        spaces_after_df (int): Number of blank lines to print after the DataFrame.

    Returns:
        None
    """
    
    if should_print:
        # Print the optional description if provided
        if description:
            print(description)
        
        # Display the DataFrame or the specified number of rows
        if header == -1:
            display(dataframe)
        else:
            display(dataframe.head(header))
        
        # Print the shape of the DataFrame (rows, columns)
        print("DataFrame shape:", dataframe.shape)
        
        # Print specified number of blank lines after displaying the DataFrame
        print("\n" * spaces_after_df)

def convert_to_rome_time(row: str) -> Tuple[int, str]:
    """
    Converts a date or datetime string to Rome time (CET/CEST) and indicates if time conversion is required.

    Parameters:
        row (str): A date or datetime string in either of the following formats:
                   - ISO 8601 with timezone (e.g., "2023-11-10T14:30:00Z")
                   - Date only (e.g., "2023-11-10")

    Returns:
        Tuple: A tuple containing:
            - int: Flag indicating if time was converted (1 if only date was provided, 0 if time was included).
            - str: The converted date or datetime string in Rome time.

    Example:
        >>> convert_to_rome_time("2023-11-10T14:30:00Z")
        (0, "2023-11-10 15:30:00")
    """

    rome_tz = pytz.timezone('Europe/Rome')

    # Check for ISO 8601 format with 'Z' (UTC) and 'T' (time separator)
    if 'Z' in row and 'T' in row:
        pattern = '%Y-%m-%dT%H:%M:%S%z'  # Full datetime pattern with timezone
        character_split = '+'  # For splitting datetime and timezone in the final output
        tbc = 0  # Indicates no conversion needed for time (full datetime input)
    else:
        pattern = '%Y-%m-%d'  # Date-only pattern
        row = row.strip('T').strip('Z')  # Clean up extraneous characters
        character_split = ' '  # To split date from any extraneous whitespace in final output
        tbc = 1  # Indicates date-only input (time conversion needed)

    # Parse the string according to the determined pattern
    dt = datetime.strptime(row, pattern)

    # Convert to Rome time and format the result without timezone info
    dt_rome = str(dt.astimezone(rome_tz)).split(character_split)[0]

    return tbc, dt_rome

def add_nan_columns(df: pd.DataFrame, fixed_columns: List[str]) -> pd.DataFrame:
    """
    Adds specified columns to a DataFrame with NaN (None) values if they don't already exist.

    Parameters:
        df (pd.DataFrame): The original DataFrame.
        fixed_columns (List[str]): A list of column names to ensure exist in the DataFrame. 
                                   If a column is missing, it is added with NaN (None) values.

    Returns:
        pd.DataFrame: A new DataFrame with the specified columns, where missing columns are filled with NaN.
    
    Example:
        >>> df = pd.DataFrame({'A': [1, 2, 3], 'B': [4, 5, 6]})
        >>> add_nan_columns(df, ['A', 'B', 'C'])
        Returns a DataFrame with columns ['A', 'B', 'C'], where 'C' will be filled with NaN.
    """

    # Create a copy of the DataFrame to avoid modifying the original DataFrame
    df_copy = df.copy()

    # Add missing columns with NaN values
    for column in fixed_columns:
        if column not in df_copy.columns:
            df_copy[column] = None  # Assign NaN (None) to the missing column

    # Return the DataFrame with the columns in the specified order
    return df_copy[fixed_columns]

def read_xml_tree(
    feed: str,
    outletAuthKey: str,
    access_token: str,
    tournament_id: str = '',
    fixture_id: str = '',
    contestant_id: str = '',
    dlt: str = '',
    pgNm: str = '',
    pgSz: str = '',
    id_list: str = '',
    write_feed: bool = False,
    print_url: bool = True
) -> str:
    """
    Fetches XML data from a specified feed URL, with optional parameters for tournament, fixture, and other identifiers.
    The function supports writing the fetched XML to a file and printing the constructed URL.

    Parameters:
        feed (str): The specific feed identifier to fetch data for.
        outletAuthKey (str): The outlet authorization key used in the API request.
        access_token (str): The Bearer token used for authorization in API requests.
        tournament_id (str, optional): The tournament identifier (default is '').
        fixture_id (str, optional): The fixture identifier (default is '').
        contestant_id (str, optional): The contestant identifier (default is '').
        dlt (str, optional): The deletion type (default is '').
        pgNm (str, optional): The page number (default is '').
        pgSz (str, optional): The page size (default is '').
        id_list (str, optional): Comma-separated list of IDs (default is '').
        write_feed (bool, optional): If True, the function writes the XML data to a file (default is False).
        print_url (bool, optional): If True, prints the constructed URL for the feed request (default is True).

    Returns:
        str: The raw XML data fetched from the API.

    Raises:
        ValueError: If an unrecognized feed identifier is provided.
    """
    
    # Mapping of feed names to corresponding URLs
    feed_urls = {
        'MA0': f"{BASE_PATH}/tournamentcalendar/{outletAuthKey}/authorized?_fmt=xml&_rt=b",
        'MA1_update': f"{BASE_PATH}/match/{outletAuthKey}?_pgSz={pgSz}&_rt=b&_fmt=xml&lineups=no&live=yes&tmcl={tournament_id}",
        'MA1_detailed_update': f"{BASE_PATH}/matchdetailed/{outletAuthKey}?_pgSz={pgSz}&_fmt=xml&_rt=b&live=yes&lineups=no&tmcl={tournament_id}",
        'MA2_update': f"{BASE_PATH}/matchstats/{outletAuthKey}?fx={id_list}&_pgSz={pgSz}&_fmt=xml&_rt=b&detailed=no",
        'MA2_detailed_update': f"{BASE_PATH}/matchstats/{outletAuthKey}?fx={id_list}&_pgSz={pgSz}&_fmt=xml&_rt=b&detailed=yes",
        'MA39': f"{BASE_PATH}/remoteaggregatedevents/{outletAuthKey}?fx={id_list}&_rt=b&_fmt=xml",
        'MA44_fifa': f"{BASE_PATH}/remoteaggregatedfitness/{outletAuthKey}?fx={id_list}&_rt=b&_fmt=xml&type=fifa",
        'MA44_historical': f"{BASE_PATH}/remoteaggregatedfitness/{outletAuthKey}?fx={id_list}&_rt=b&_fmt=xml&type=historical",
        'MA13': f"{BASE_PATH}/possessionevent/{outletAuthKey}?fx={id_list}&_pgSz={pgSz}&_fmt=xml&_rt=b",
        'MA3': f"{BASE_PATH}/matchevent/{outletAuthKey}/{fixture_id}?_fmt=xml&_rt=b",
        'MA35': f"{BASE_PATH}/remoteevents/{outletAuthKey}/{fixture_id}?_fmt=xml&_rt=b",
        'TM1': f"{BASE_PATH}/team/{outletAuthKey}?tmcl={tournament_id}&_rt=b&_fmt=xml&detailed=yes&_pgSz={pgSz}",
        'TM3': f"{BASE_PATH}/squads/{outletAuthKey}?_fmt=xml&_rt=b&tmcl={tournament_id}&_pgSz={pgSz}",
        'TM4': f"{BASE_PATH}/seasonstats/{outletAuthKey}?_rt=b&_fmt=xml&tmcl={tournament_id}&ctst={contestant_id}&detailed=yes&_pgSz={pgSz}",
        'Mappings_contestant': f"{BASE_PATH}/mappings/{outletAuthKey}?_pgSz={pgSz}&idType=urn:perform:uuid:contestant&idList={id_list}&_rt=b&_fmt=xml",
        'Mappings_fixture': f"{BASE_PATH}/mappings/{outletAuthKey}?_pgSz={pgSz}&idType=urn:perform:uuid:fixture&idList={id_list}&_rt=b&_fmt=xml",
        'Mappings_person': f"{BASE_PATH}/mappings/{outletAuthKey}?_pgNm={pgNm}&idType=urn:perform:uuid:person&idList={id_list}&_rt=b&_fmt=xml",
        'Venues': f"{BASE_PATH}/venues/{outletAuthKey}?_fmt=xml&_rt=b&tmcl={tournament_id}&_pgNm={pgNm}",
        'MAR_update': f"{BASE_PATH}/matchreference/{outletAuthKey}?_rt=b&_fmt=xml&_rdlt={dlt}&type=ma3"
    }

    # Print the constructed URL if requested
    if print_url:
        print(feed_urls[feed])

    # Get the URL for the specified feed
    sdapi_get_url = feed_urls.get(feed, None)
    
    # Raise an exception if the feed is not found
    if sdapi_get_url is None:
        raise ValueError(f"Unexistent feed: {feed}")
    
    status_code = -1
    # Set up headers for the GET request
    HEADERS = {'Authorization': f'Bearer {access_token}'}

    # Make the API request and retry if the response status code is not 200, 404, 403, or 500
    while status_code not in [200, 404, 403, 500]:
        start_time = time()
        response = requests.get(sdapi_get_url, headers=HEADERS)
        end_time = time()
        print(f"Execution time for GET request: {round(end_time - start_time, 2)} sec")
        status_code = response.status_code
        print("--------------------------------------------")
        print(f"GET API request: {sdapi_get_url}")
        print(f"Status code of GET request: {status_code}")
        print("--------------------------------------------")
        
    # Clean up the XML data by removing the XML declaration
    xml_data = response.text.replace('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>', '')

    # Optionally write the XML data to a file
    if write_feed:
        today = date.today().strftime('%Y%m%d')
        root = ET.fromstring(xml_data)
        tree = ET.ElementTree(root)
        ET.indent(tree, space="\t", level=0)
        tree.write(f'{feed}/{feed}_feed_xml/{feed}_feed_{today}.xml', encoding="utf-8")

    return xml_data

# Helper function to generate a new access token if necessary
def get_access_token(outletAuthKey: str) -> str:
    """
    Retrieves a new OAuth access token if the current token is expired or doesn't exist.
    
    Parameters:
        outletAuthKey (str): The key used for authenticating the OAuth request.
    
    Returns:
        str: The access token.
    """
    # Token fetching logic (simplified)
    post_url = f"https://oauth.performgroup.com/oauth/token/{outletAuthKey}?_fmt=json&_rt=b"
    timestamp = int(round(time() * 1000))
    key = str.encode(outletAuthKey + str(timestamp) + SECRET)
    unique_hash = hashlib.sha512(key).hexdigest()

    HEADERS = {
        'Content-Type': 'application/x-www-form-urlencoded',
        'Authorization': f'Basic {unique_hash}',
        'Timestamp': str(timestamp)
    }
    
    BODY = {'grant_type': 'client_credentials', 'scope': 'b2b-feeds-auth'}
    
    response = requests.post(post_url, data=BODY, headers=HEADERS)
    
    if response.status_code == 200:
        return response.json()['access_token']
    else:
        raise Exception(f"Failed to obtain access token. Status code: {response.status_code}")

def fetch_feed_data(
    feed: str,
    outletAuthKey: str,
    access_token: str,
    tournament_id: str,
    pgSz: str,
    dlt: str,
    id_list: str,
    write_feed: bool,
    print_url: bool,
    pgNm: str
) -> Tuple[str, str]:
    """
    Helper function to fetch the XML data based on the feed type.
    
    Parameters:
        feed (str): The type of feed.
        outletAuthKey (str): The authentication key.
        access_token (str): The OAuth access token.
        tournament_id (str): Tournament ID.
        pgSz (str): Pagination size.
        dlt (str): Data filter.
        id_list (str): List of IDs.
        write_feed (bool): Whether to write the feed data.
        print_url (bool): Whether to print the request URL.
        pgNm (str): The page number.

    Returns:
        Tuple: The XML string and the check_element string.
    """
    feed_to_check_element = {
        'MA1_update': 'match',
        'MA1_detailed_update': 'match',
        'Venues': 'venue',
        'MA0': 'competition',
        'Mappings_contestant': 'mapping',
        'Mappings_fixture': 'mapping',
        'Mappings_person': 'mapping',
        'MA2_detailed_update': 'matchStats',
        'MA2_update': 'matchStats',
        'MA39': 'remoteAggregatedEvents',
        'MA44_fifa': 'remoteAggregatedFitness',
        'MA44_historical': 'remoteAggregatedFitness',
        'MAR_update': 'matchInfo',
        'MA13': 'possessionEvents',
        'TM1': 'contestant',
        'TM3': 'squad'
    }

    # Use dictionary to get the check_element directly, defaulting to None if feed is not found
    check_element = feed_to_check_element.get(feed, None)

    base_MA = read_xml_tree(feed, outletAuthKey, access_token, tournament_id, pgSz, dlt, id_list, write_feed, print_url, pgNm)
    return base_MA, check_element


def pagination_function(
    feed: str,
    tournament_id: str = '',
    pgSz: str = '',
    dlt: str = '',
    id_list: str = '',
    write_feed: bool = False,
    print_url: bool = False,
    specific_page: Optional[int] = None,
    all_pages: bool = False
) -> List[ET.ElementTree, str, str]:
    """
    Fetches paginated data from an API and returns the corresponding XML tree and content.
    
    Parameters:
        feed (str): The type of feed to retrieve data for.
        tournament_id (str, optional): Tournament ID for filtering. Default is ''.
        pgSz (str, optional): Pagination size. Default is ''.
        dlt (str, optional): Data filter. Default is ''.
        id_list (str, optional): A list of IDs to filter data. Default is ''.
        write_feed (bool, optional): Whether to write the feed data to a file. Default is False.
        print_url (bool, optional): Whether to print the request URL. Default is False.
        specific_page (int, optional): The page number to retrieve. Default is None.
        all_pages (bool, optional): Whether to fetch all pages. Default is False.
    
    Returns:
        List: The final XML tree, XML content as string, and the check_element string.
    """
    flag_pagination = False
    conta = 1
    base_tree = ET.Element("root")
    root_MA = ''
    outletAuthKey = '**************'  # Replace with actual key

    # Get the access token
    start_time = time()
    access_token = None
    try:
        # Check if the token already exists and is valid
        resp = S3_CLIENT.get_object(Bucket="opta-data-raw", Key="SDAPI/token.json")
        resp_dict = json.loads(resp['Body'].read().decode('utf-8'))
        expiration_timestamp = int(resp_dict['expiration_timestamp'])

        if int(round(time() * 1000)) >= (expiration_timestamp - 7200 * 1000):
            access_token = get_access_token(outletAuthKey)  # Token expired or doesn't exist
        else:
            access_token = resp_dict['access_token']
    except ClientError as e:
        if e.response['Error']['Code'] == 'NoSuchKey':
            access_token = get_access_token(outletAuthKey)

    # Store the updated token in S3 if needed
    data = {
        "access_token": access_token,
        "expiration_timestamp": int(round(time() * 1000)) + 3600000  # Token valid for 1 hour
    }
    json_string = json.dumps(data)
    S3_RESOURCE.Bucket("opta-data-raw").put_object(Key="SDAPI/token.json", Body=json_string)
    
    end_time = time()
    print(f"Token retrieval and validation time: {round(end_time - start_time, 2)} sec")

    while not flag_pagination:
        prev_root_MA = root_MA

        # Use specific page number if provided, otherwise use default
        pgNm = str(conta) if specific_page is None else specific_page

        # Fetch XML data based on feed type
        base_MA, check_element = fetch_feed_data(feed, outletAuthKey, access_token, tournament_id, pgSz, dlt, id_list, write_feed, print_url, pgNm)

        root_MA = base_MA
        
        if '<errorCode' not in root_MA and root_MA != prev_root_MA:
            root_ET = ET.fromstring(root_MA)
            if conta == 1:
                base_tree = root_ET
                if specific_page is not None or all_pages:
                    flag_pagination = True
            else:
                for child in root_ET:
                    base_tree.append(child)
            conta += 1
        else:
            flag_pagination = True

    start_time = time()
    final_tree = ET.ElementTree(base_tree)
    ET.indent(final_tree, space="\t", level=0)
    xml_content = ET.tostring(final_tree, encoding='unicode', xml_declaration=False)
    end_time = time()
    print(f"XML conversion time: {round(end_time - start_time, 2)} sec")

    return [final_tree, xml_content, check_element]

def add_none(new_dict: Dict[str, List[Optional[str]]]) -> Dict[str, List[Optional[str]]]:
    """
    This function takes a dictionary where the keys are strings and the values are lists of strings (or None).
    It ensures that all lists in the dictionary are of the same length by appending None to shorter lists,
    so that they match the length of the longest list.
    
    Parameters:
        new_dict (Dict[str, List[Optional[str]]]): The input dictionary, where each key has a list of values
                                                   (strings or None). The function ensures the lists are equal in length.

    Returns:
        new_dict (Dict[str, List[Optional[str]]]): The updated dictionary with equal-length lists, where shorter lists are
                                        padded with None values.
    """
    
    max_length = 0
    if len(new_dict) > 0:
        max_length = max(len(lst) for lst in new_dict.values())
    
    # Add None values to the lists to make them the same length
    for key in new_dict:
        new_dict[key] += [None] * (max_length - len(new_dict[key]))

    return new_dict

def child_elaboration(match_elem: ET.Element, match_dict: Dict[str, List[str]]) -> Dict[str, List[str]]:
    """
    This function processes an XML element and extracts its children and attributes.
    It stores this information in a dictionary (`match_dict`), where keys are formed
    by combining the tag names and attributes, and values are lists of corresponding 
    attribute values or text content. If a child element has no value, `None` is added
    to the list to maintain consistent lengths across keys.
    
    Parameters:
        match_elem (ET.Element): The XML element whose child elements are being processed.
        match_dict (Dict[str, List[str]]): A dictionary that will be updated with extracted data.

    Returns:
        match_dict (Dict[str, List[str]]): The updated dictionary containing extracted elements and their values.
    """

    # List of child tags for the current XML element
    child_tags: List[str] = [child.tag for child in match_elem]
    done_tags: List[str] = []  # List to keep track of tags that have been processed

    for child_elem in match_elem:
        # If the child element's tag has already been processed
        if child_elem.tag in child_tags:
            # Process attributes of the child element, if any
            if child_elem.attrib:
                for child_attrib in child_elem.attrib:
                    key_tag: str = f'{child_elem.tag}_{child_attrib}'
                    # If the key already exists in the dictionary, append the attribute value
                    if key_tag in match_dict:
                        match_dict[key_tag] = match_dict[key_tag] + [child_elem.attrib.get(f"{child_attrib}")]
                    else:
                        # If the key does not exist, initialize with None and the attribute value
                        match_dict[key_tag] = [None]*done_tags.count(child_elem.tag) + [child_elem.attrib.get(f"{child_attrib}")]

            # If the text content of the element is not empty, add it to the dictionary
            if not(child_elem.text is None or child_elem.text.strip() == ''):
                if f'{child_elem.tag}_text' not in match_dict:
                    match_dict[f'{child_elem.tag}_text'] = [None]*done_tags.count(child_elem.tag) + [child_elem.text]
                else:
                    match_dict[f'{child_elem.tag}_text'] = match_dict[f'{child_elem.tag}_text'] + [child_elem.text]

        # Mark the tag as processed
        done_tags.append(child_elem.tag)
        
        # Recursively process child elements if they exist
        if len(child_elem) > 0:
            match_dict = child_elaboration(child_elem, match_dict)
        
        # Call add_none function to normalize the lengths of the lists in the dictionary
        match_dict = add_none(match_dict)

    return match_dict

def custom_sort(column: str, prefix_weights: Dict[str, int]) -> Tuple[int, str]:
    """
    This function is used for sorting columns based on a prefix. The function 
    extracts the prefix (before the first underscore) from the column name, 
    looks up its corresponding weight from the `prefix_weights` dictionary, 
    and returns a tuple containing the weight and the column name.
    
    Parameters:
        column (str): The column name to be sorted.
        prefix_weights (Dict[str, int]): A dictionary mapping prefixes to sorting weights.

    Returns:
        Tuple[int, str]: A tuple containing the sorting weight (based on the prefix)
                         and the original column name.
    """

    return (prefix_weights.get(column.split('_')[0], 3), column)

def define_dlt(feed: str, database, output_location: str) -> List[str]:
    """
    This function retrieves the update calendar from a database for a specific feed, 
    adjusts the 'last_update_date' field (converting it to a different timezone), 
    and returns the DLT (Data Load Time) in two formats: UTC and Rome time.
    
    Parameters:
        feed (str): The feed identifier for which to fetch the update calendar.
        database: The database connection or cursor to execute the query.
        output_location (str): The location to store or process the output.

    Returns:
        List: A list containing two DLT values in string format:
                   1. UTC DLT.
                   2. Rome time DLT.
    """
    # SQL query to fetch the update calendar for the given feed
    sql_query_update_calendar: str = f"""
                    SELECT *
                    FROM opta.ma_update_calendar
                    WHERE feed = '{feed}'
                """

    # Execute the query and convert the result to a DataFrame
    query_execution_df_update_calendar: pd.DataFrame = from_query_to_df(sql_query_update_calendar, database, output_location)
    query_execution_df_update_calendar['last_update_date'] = pd.to_datetime(query_execution_df_update_calendar['last_update_date'])
    
    # Print the DataFrame for inspection
    print_and_display(query_execution_df_update_calendar, should_print=True)
    
    # Adjust the 'last_update_date' by subtracting 3 days and 1 hour
    dlt_rome_time: str = query_execution_df_update_calendar['last_update_date'].iloc[0].strftime('%Y-%m-%d %H:%M:%S')
    query_execution_df_update_calendar['last_update_date'] = query_execution_df_update_calendar['last_update_date'] - pd.Timedelta(hours=1) - pd.Timedelta(days=3)
    
    # Return the adjusted DLT values in UTC and Rome time formats
    dlt: str = query_execution_df_update_calendar['last_update_date'].iloc[0].strftime('%Y-%m-%dT%H:%M:%SZ')
    return [dlt, dlt_rome_time]

def define_query_execution_calendar(feed: str, timestamp_starting_glue: str) -> pd.DataFrame:
    """
    This function creates a DataFrame containing the feed and the last update date 
    (converted from a given timestamp string), which can be used to update the query 
    execution calendar.

    Parameters:
        feed (str): The feed identifier to be included in the DataFrame.
        timestamp_starting_glue (str): The starting timestamp in the format '%Y-%m-%d %H:%M:%S'
                                       to be converted to a datetime object for the 'last_update_date'.

    Returns:
        pd.DataFrame: A DataFrame with the feed and last update date.
    """
    # Prepare the data to be written into a DataFrame
    query_execution_df_update_calendar_to_be_write_data: Dict[str, List[str]] = {
        'feed': [feed],
        'last_update_date': [datetime.strptime(timestamp_starting_glue, '%Y-%m-%d %H:%M:%S')]
    }

    # Create the DataFrame from the data
    query_execution_df_update_calendar_to_be_write_df: pd.DataFrame = pd.DataFrame(query_execution_df_update_calendar_to_be_write_data)
    
    return query_execution_df_update_calendar_to_be_write_df

def calculate_minutes_MA2(row: pd.Series) -> List[float]:
    """
    This function calculates the match minutes for different events (substitutions, red cards, etc.)
    based on various data points in the given row. It computes the time in seconds for different periods
    of the game, accounting for substitutions, red cards, and extra time.
    
    Parameters:
        row (pd.Series): A row of data from a pandas DataFrame that contains all necessary columns to calculate the minutes.
        
    Returns:
        List[float]: A list of calculated minutes for different game periods and events, where the last element represents the total time.
    """
    
    # Extracting relevant values from the row (of type pd.Series) for calculations.
    gs: int = row['stat_text_gameStarted']  # Game started indicator (1 = started, 0 = not started)
    total_sub_off: int = row['stat_text_totalSubOff']  # Total number of substitutions off
    total_sub_on: int = row['stat_text_totalSubOn']  # Total number of substitutions on
    Booking_Card_Red: int = row['stat_text_redCard']  # Red card booking indicator
    Booking_Period_Red: int = row['card_periodId']  # Period in which the red card was issued
    Booking_Min_Red: float = row['card_timeMinute'] * 60 + row['card_timeSeconds']  # Red card booking time in seconds
    Substitution_Min_on: float = row['substitute_timeMinute_on'] * 60 + row['substitute_timeSeconds_on']  # Substitution on time in seconds
    Substitution_Period_on: int = row['substitute_periodId_on']  # Period of the substitution on
    Substitution_Min_off: float = row['substitute_timeMinute_off'] * 60 + row['substitute_timeSeconds_off']  # Substitution off time in seconds
    Substitution_Period_off: int = row['substitute_periodId_off']  # Period of the substitution off
    First_Half_Time: float = row['period_lengthMin_1'] * 60 + row['period_lengthSec_1']  # First half duration in seconds
    Second_Half_Time: float = row['period_lengthMin_2'] * 60 + row['period_lengthSec_2']  # Second half duration in seconds
    First_Half_Extra_Time: float = row['period_lengthMin_3'] * 60 + row['period_lengthSec_3']  # First half extra time in seconds
    Second_Half_Extra_Time: float = row['period_lengthMin_4'] * 60 + row['period_lengthSec_4']  # Second half extra time in seconds

    # List of the game periods and the corresponding canonical times (reference times in seconds)
    lista_time: List[float] = [First_Half_Time, Second_Half_Time, First_Half_Extra_Time, Second_Half_Extra_Time]
    lista_canonic_time: List[float] = [2700, 2700, 900, 900]  # Canonical times for each period (e.g., 2700 for 45 minutes)

    # Dictionary to store results, initialized to 0 for each period.
    dict_results: Dict[int, float] = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}

    if gs == 1:
        if total_sub_off == 0:
            if Booking_Card_Red == 0:
                for index, element in enumerate(lista_time):
                    dict_results[index+1] = element
                
                dict_results[5] = sum(lista_time)
                
            elif Booking_Card_Red == 1:
                cumulative_sum = 0
                for index, element in enumerate(lista_time):
                    if (index+1) == Booking_Period_Red:
                        dict_results[index+1] = Booking_Min_Red - cumulative_sum
                    else:
                        dict_results[index+1] = element*np.heaviside(Booking_Period_Red-index-1,0)
                    
                    cumulative_sum += lista_canonic_time[index]
                
                dict_results[5] = (Booking_Min_Red + 
                                    (First_Half_Time-2700)*np.heaviside(Booking_Period_Red-1,0) + 
                                    (Second_Half_Time-2700)*np.heaviside(Booking_Period_Red-2,0) + 
                                    (First_Half_Extra_Time-900)*np.heaviside(Booking_Period_Red-3,0))

        elif total_sub_off == 1:
            cumulative_sum = 0
            for index, element in enumerate(lista_time):
                
                if (index+1) == Substitution_Period_off:
                    dict_results[index+1] = Substitution_Min_off - cumulative_sum
                else:
                    dict_results[index+1] = element*np.heaviside(Substitution_Period_off-index-1,0)
                
                cumulative_sum += lista_canonic_time[index]

            dict_results[5] = (
                Substitution_Min_off + 
                (First_Half_Time-2700)*np.heaviside(Substitution_Period_off-1,0) + 
                (Second_Half_Time-2700)*np.heaviside(Substitution_Period_off-2,0) + 
                (First_Half_Extra_Time-900)*np.heaviside(Substitution_Period_off-3,0)
            )
    
    elif gs == 0:
        if total_sub_on == 1:
            if total_sub_off == 0:
                if Booking_Card_Red == 0:
                    cumulative_sum = 0
                    for index, element in enumerate(lista_time):                        
                        if (index+1) == Substitution_Period_on:
                            dict_results[index+1] = element + cumulative_sum - Substitution_Min_on
                        else:
                            dict_results[index+1] = element*np.heaviside(index+1-Substitution_Period_on,1)
                        
                        cumulative_sum += lista_canonic_time[index]

                    dict_results[5] = (
                        First_Half_Time*np.heaviside(1-Substitution_Period_on,1) + 
                        2700*np.min([2,Substitution_Period_on-1])+ 
                        Second_Half_Time*np.heaviside(2-Substitution_Period_on,1) + 
                        900*np.max([0,Substitution_Period_on-3]) + 
                        First_Half_Extra_Time*np.heaviside(3-Substitution_Period_on,1) + 
                        Second_Half_Extra_Time - 
                        Substitution_Min_on
                    )
                        
                elif Booking_Card_Red == 1:

                    cumulative_sum = 0
                    for index, element in enumerate(lista_time):                   
                        if (index+1) == Substitution_Period_on:
                            if (index+1) == Booking_Period_Red:
                                dict_results[index+1] = Booking_Min_Red - Substitution_Min_on
                            else:
                                dict_results[index+1] = element + cumulative_sum - Substitution_Min_on

                        else:
                            if (index+1) == Booking_Period_Red:
                                dict_results[index+1] = Booking_Min_Red - cumulative_sum
                            else:
                                dict_results[index+1] = element*(np.heaviside(index + 1 - Substitution_Period_on, 0) * np.heaviside(Booking_Period_Red - index - 1, 0))
                        
                        cumulative_sum += lista_canonic_time[index]
                    
                    if Substitution_Period_on == 1:
                        dict_results[5] = (
                            Booking_Min_Red +
                            First_Half_Time*np.heaviside(Booking_Period_Red-1,0) - 
                            2700*np.min([2,Booking_Period_Red-1]) + 
                            Second_Half_Time*np.heaviside(Booking_Period_Red-2,0) - 
                            900*np.max([0,Booking_Period_Red-3]) + 
                            First_Half_Extra_Time*np.heaviside(Booking_Period_Red-3,0) - 
                            Substitution_Min_on
                            )    
                    
                    elif Substitution_Period_on == 2:
                        if Booking_Period_Red == 2: 
                            dict_results[5] = Booking_Min_Red - Substitution_Min_on
                        elif Booking_Period_Red == 3: 
                            dict_results[5] = Booking_Min_Red - 5400 + Second_Half_Time + 2700 - Substitution_Min_on 
                        elif Booking_Period_Red == 4: 
                            dict_results[5] = First_Half_Extra_Time + Second_Half_Time + 2700 - Substitution_Min_on + Booking_Min_Red - 6300
                        
                    
                    elif Substitution_Period_on == 3:
                        if Booking_Period_Red == 3: 
                            dict_results[5] = Booking_Min_Red - Substitution_Min_on 
                        elif Booking_Period_Red == 4: 
                            dict_results[5] = First_Half_Extra_Time + 5400 - Substitution_Min_on + Booking_Min_Red - 6300
                    elif Substitution_Period_on == 4: 
                        dict_results[5] = Booking_Min_Red - Substitution_Min_on
      
            elif total_sub_off == 1:
                cumulative_sum = 0
                for index, element in enumerate(lista_time):                   
                    if (index+1) == Substitution_Period_on:
                        if (index+1) == Substitution_Period_off:
                            dict_results[index+1] = Substitution_Min_off - Substitution_Min_on
                        else:
                            dict_results[index+1] = element + cumulative_sum - Substitution_Min_on

                    else:
                        if (index+1) == Substitution_Period_off:
                            dict_results[index+1] = Substitution_Min_off - cumulative_sum
                        else:
                            dict_results[index+1] = element*(np.heaviside(index + 1 - Substitution_Period_on, 0) * np.heaviside(Substitution_Period_off - index - 1, 0))
                    
                    cumulative_sum += lista_canonic_time[index]

                if Substitution_Period_on == 1: 
                        if Substitution_Period_off == 1: 
                            dict_results[5] = Substitution_Min_off - Substitution_Min_on
                        elif Substitution_Period_off == 2: 
                            dict_results[5] = Substitution_Min_off - 2700 + First_Half_Time - Substitution_Min_on
                        elif Substitution_Period_off == 3: 
                            dict_results[5] = Second_Half_Time + Substitution_Min_off - 5400 + First_Half_Time - Substitution_Min_on
                        elif Substitution_Period_off == 4: 
                            dict_results[5] = First_Half_Extra_Time + Second_Half_Time + Substitution_Min_off - 6300 + First_Half_Time - Substitution_Min_on 
                elif Substitution_Period_on == 2:
                    if Substitution_Period_off == 2: 
                        dict_results[5] = Substitution_Min_off - Substitution_Min_on 
                    elif Substitution_Period_off == 3: 
                        dict_results[5] = Substitution_Min_off - 5400 + Second_Half_Time + 2700 - Substitution_Min_on
                    elif Substitution_Period_off == 4: 
                        dict_results[5] = First_Half_Extra_Time + Second_Half_Time + 2700 - Substitution_Min_on + Substitution_Min_off - 6300
                elif Substitution_Period_on == 3:
                    if Substitution_Period_off == 3: 
                        dict_results[5] = Substitution_Min_off - Substitution_Min_on 
                    elif Substitution_Period_off == 4: 
                        dict_results[5] = First_Half_Extra_Time + 5400 - Substitution_Min_on + Substitution_Min_off - 6300
                elif Substitution_Period_on == 4: 
                    dict_results[5] = Substitution_Min_off - Substitution_Min_on
    return list(dict_results.values())

def mapping_function(
    main_df: pd.DataFrame, 
    main_df_mappings: pd.DataFrame, 
    join_left_keys: List[str], 
    join_right_keys: List[str], 
    code_version_col: str, 
    columns_to_drop: List[str], 
    columns_list: List[str], 
    columns_renames: Dict[str, str], 
    join_type: str = 'inner'
) -> pd.DataFrame:
    """
    Maps the `main_df` dataframe with another dataframe `main_df_mappings` based on the provided keys and transformation rules.
    Performs join operations, drops columns, renames columns, and adds additional columns.

    Parameters:
        main_df (pd.DataFrame): The main dataframe that will be mapped.
        main_df_mappings (pd.DataFrame): The dataframe that will be used for the mapping.
        join_left_keys (List[str]): List of column names to join on in the left (main) dataframe.
        join_right_keys (List[str]): List of column names to join on in the right (mapping) dataframe.
        code_version_col (str): The version code to be added to the result as a new column.
        columns_to_drop (List[str]): Columns to be dropped after merging.
        columns_list (List[str]): List of columns to select after merging and transformations.
        columns_renames (Dict[str, str]): A dictionary for renaming columns after the selection.
        join_type (str, optional): Type of join to perform (default is 'inner'). Can be 'left', 'right', 'outer', etc.

    Returns:
        pd.DataFrame: The transformed dataframe after applying the necessary mappings, joins, and transformations.
    """
    
    # Merge the main dataframe with the mappings dataframe using the provided join keys.
    mapped_df = (
        main_df.merge(
            main_df_mappings, 
            left_on=join_left_keys, 
            right_on=join_right_keys, 
            how=join_type  # Specify the type of join (inner, left, etc.)
        )
    ).drop(columns=columns_to_drop)  # Drop specified columns after merging.
    
    # Add additional columns: 'glue_date' with the current time (1 hour ahead of Rome timezone) and 'code_version'.
    mapped_df['glue_date'] = datetime.now(pytz.timezone('Europe/Rome')) + timedelta(hours=1)
    mapped_df['code_version'] = code_version_col
    
    try:
        # Select the specified columns and rename them as per the provided renaming dictionary.
        mapped_df = (mapped_df[columns_list]).rename(columns=columns_renames)
    except KeyError as e:
        # If KeyError occurs (e.g., some columns are missing), handle the error gracefully.
        err_str = e.args[0]
        
        # Define regex patterns to detect the missing columns in the error message.
        pattern_1 = r"\[.*?\] not in index"
        pattern_2 = r"\[Index\((\[.*?\])(?:, dtype='object')?\)\] are in the \[.*?\]"

        # Check if the error message matches the patterns indicating missing columns.
        if re.search(pattern_1, err_str) or re.search(pattern_2, err_str):
            # Extract missing columns from the error message using regular expressions.
            missing_columns = re.findall(r"(?<!dtype=)'[^']+'", err_str)
            
            # Add missing columns with NaN values to the mapped dataframe.
            for el in missing_columns:
                missing_column = el[1:-1]  # Remove quotes around the column name.
                mapped_df[missing_column] = np.nan

            # After adding missing columns, attempt to select and rename the columns again.
            mapped_df = (mapped_df[columns_list]).rename(columns=columns_renames)

    return mapped_df

def hashmap_table_handler(
    op: int, 
    main_df: pd.DataFrame, 
    feed_val: str, 
    tour_cal_opid_val: str, 
    tour_cal_id_val: str, 
    comp_opid_val: str, 
    comp_id_val: str, 
    hash_val: str, 
    res,
    dest_bucket: str, 
    file: str
) -> Optional[pd.DataFrame]:
    """
    Handles operations for the hashmap table including uploading to an S3 bucket, adding a new row,
    or updating an existing row in the dataframe.

    Parameters:
        op (int): Operation type. 0 for uploading the dataframe to S3, 
                  1 for adding a new row, and 2 for updating an existing row.
        main_df (pd.DataFrame): The dataframe representing the hashmap table.
        feed_val (str): The feed identifier to use for adding or updating rows.
        tour_cal_opid_val (str): The tournament calendar operation ID.
        tour_cal_id_val (str): The tournament calendar ID.
        comp_opid_val (str): The competition operation ID.
        comp_id_val (str): The competition ID.
        hash_val (str): The hash value to store in the dataframe.
        res: The S3 client (from boto3) used for interaction with AWS S3.
        dest_bucket (str): The S3 bucket name where the file will be uploaded or accessed.
        file (str): The name of the file being uploaded, used for logging.

    Returns:
        Optional[pd.DataFrame]: The updated dataframe if the operation is adding or updating a row,
                                 otherwise None (for uploading to S3).
    """
    if op == 0:
        # Put the updated hashmap_table dataframe into the S3 Bucket as a .parquet file
        try:
            key = "SDAPI/hash_map_table/hashmap_table.parquet"

            # Upload the dataframe as a parquet file to the specified S3 bucket.
            res.Bucket(dest_bucket).put_object(Key=key, Body=main_df.to_parquet())
            print(f"Hashmap table updated and {file}.parquet uploaded")
        except ClientError as ex:
            # Handle the error if the specified key does not exist.
            if ex.response['Error']['Code'] == 'NoSuchKey':
                print(f'An error occurred (NoSuchKey) when calling the GetObject operation: The specified key {key} does not exist.')
    
    elif op == 1:
        # Add a new row into the hashmap table
        new_row = {
            'feed': feed_val,
            'tournament_calendar_opid': tour_cal_opid_val,
            'tournament_calendar_id': tour_cal_id_val,
            'competition_opid': comp_opid_val,
            'competition_id': comp_id_val,
            'hash_xml': hash_val
        }
        
        # Append the new row to the dataframe and return the updated dataframe
        main_df = main_df.append(new_row, ignore_index=True)
        return main_df
    
    elif op == 2:
        # Replace the value of the 'hash_xml' column for a specific row based on feed and tournament_calendar_id
        main_df.loc[
            (main_df['feed'] == feed_val) & (main_df['tournament_calendar_id'] == tour_cal_id_val), 
            'hash_xml'
        ] = hash_val
        
        # Return the updated dataframe
        return main_df