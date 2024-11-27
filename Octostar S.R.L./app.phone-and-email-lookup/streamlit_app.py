import streamlit as st
import requests
import os
import json
from typing import TypedDict, List, Optional
from PIL import Image
from datetime import datetime
import phonenumbers
from phonenumbers import NumberParseException, is_valid_number
import re
import time
import base64
from io import BytesIO
from typing import Any, Dict, List, Union

from octostar.client import dev_mode
from streamlit_octostar_utils.octostar.client import impersonating_running_user
from streamlit_octostar_utils.octostar.permissions import get_workspaces
from streamlit_octostar_utils.style.common import hide_streamlit_header
from octostar.utils.workspace.permissions import PermissionLevel
from octostar.utils.ontology import query_ontology
from octostar.utils.workspace import write_file

from streamlit_octostar_research.desktop import get_context
from octostar.utils.jobs.apps import get_app_secret

ESPYSYS_API_KEY = get_app_secret.sync("ESPYSYS_API_KEY")

class EntityData(TypedDict):
    os_workspace: str
    entity_id: str
    entity_type: str
    entity_label: str
    os_last_updated_at: str
    concept_name: str
class ContinueException(Exception):
    def __init__(self, context_validity, message=None):
        self.message = message
        self.context_validity = context_validity
        super().__init__(self.message)

def set_entities_to_state(entities: List[EntityData], client, is_person: bool = False, search: bool = False):
    with st.spinner("Retrieving information..."):
        if is_person:
            entity_id = entities[0].get('entity_id') if entities else None
            if entity_id:
                email_phone_query = f"""
                    SELECT DISTINCT
                        owns[asset].entity_type, 
                        owns[asset].entity_label 
                    FROM dtimbr.person dp 
                    WHERE 
                        owns[asset].entity_id IS NOT NULL AND 
                        owns[asset].entity_type IN ('email_address', 'phone_number') AND
                        entity_id = '{entity_id}'
                """
                entities = client.execute(query_ontology.sync, email_phone_query)
                phone_numbers = [e.get('entity_label') for e in entities if e.get('entity_type') == 'phone_number']
                email_addresses = [e.get('entity_label') for e in entities if e.get('entity_type') == 'email_address']
            else:
                phone_numbers = []
                email_addresses = []
        else:
            entity_type_key = 'os_concept' if search else 'concept_name'
            phone_numbers = [e.get('entity_label') for e in entities if e.get(entity_type_key) == 'phone_number']
            email_addresses = [e.get('entity_label') for e in entities if e.get(entity_type_key) in {'email', 'email_address'}]

    st.session_state['context']['phone_numbers'] = phone_numbers
    st.session_state['context']['email_addresses'] = email_addresses


def fetch_entities_from_context(client) -> Optional[List[EntityData]]:
    context = get_context()
    if not context:
        return None

    st.session_state.setdefault('context', {})

    workspace_id = context.get('workspace', {}).get('workspace', {}).get('entity_id')
    if workspace_id:
        st.session_state['context']['workspace_id'] = workspace_id

    item = context.get('item', {})

    entities = []
    is_person = False
    search = False

    if item.get('os_concept') == 'person':
        entities = [item]
        is_person = True
    else:
        entities = item.get('os_item_content', {}).get('entities', [])
        if entities:
            is_person = entities[0].get('concept_name') == 'person'
        else:
            entities = [item]
            search = True

    set_entities_to_state(entities=entities, client=client, is_person=is_person, search=search)
    return entities


@impersonating_running_user()
@dev_mode(os.environ.get('OS_DEV_MODE'))
def initialize(client=None):
    st.session_state['context'] = {
        'phone_numbers': [],
        'email_addresses': [],
        'workspace_id': ''
    }
    st.session_state['input'] = {
        'workspaces': None,
        'phone_number': None,
        'phone_numbers_formatted': [],
        'phone_choice': None,
        'email_choice': None,
        'last_phone_choice': None,
        'last_email_choice': None,
        'diz_phone_result': {},
        'diz_email_result': {},
        'email_input': [],
        'workspace_id': 'maenza_ws'
    }
    st.session_state['state'] = {
        'homepage': True,
        'phonepage': False,
        'emailpage': False,
        'click_lookup_number': False,
        'click_lookup_email': False,
        'recover_api': False,
        'save_options': dict(),
        'saved_succesfull': False,
        'whatsapp_image_extraction': None,
        'session': 0,
        'session_mail': None,
        'session_number': None,
        'radio_to_radio': False,
        'radio_to_radio_index': None,
        'json_output_phone': {},
        'json_output_email': {}
    }
    st.session_state['errors'] = {
        'no_workspaces': False,
        'indexing_failed': False,
        'saving_failed': False
    }
    st.session_state['initialized'] = True


def send_request(url, headers, type='GET', body=None):
    try:
        if type =='GET':
            response = requests.get(url, headers=headers)
        elif type == 'POST':
            response = requests.post(url, headers=headers, json=body)
        return response.json()
    except requests.RequestException as e:
        print(f"An error occurred: {e}")


def send_object(text, type='phone'):

    if type == 'phone':
        lookupId = 86
        keyword = 'combined_phone'
    elif type == 'email':
        lookupId = 129
        keyword = 'combined_email'

    body = {
    "key": ESPYSYS_API_KEY,
    "value": text,
    "lookupId": lookupId
    }

    url = f'https://irbis.espysys.com/api/developer/{keyword}'

    headers = {
        'accept': 'application/json',
        'Content-Type': 'application/json'
    }

    post_response = send_request(url, headers=headers, type='POST', body=body)

    try:
        body = {
            "key": ESPYSYS_API_KEY,
            "id": post_response['id']
            }
        url = f"https://irbis.espysys.com/api/request-monitor/api-usage/{body['id']}?key={ESPYSYS_API_KEY}"
        status = 'in_progress'

        while status!= 'finished':
            get_response = send_request(url, headers=headers, type='GET', body=body)
            status = get_response['status']
            print(status)
        return get_response
    except Exception:
        st.error("Server unreachable, please reload the page and check https://irbis.espysys.com")
        st.stop()

def validate_phone_number(clened_phones):
    valid_numbers = []
    phone_pattern = r'\+?\d{1,3}[-.\s]?\d{4,14}'

    found_numbers = re.findall(phone_pattern, clened_phones)

    if not found_numbers:
        return False, None # If not find valid number(s) (empty list), interrupt and return False

    for phone_number in found_numbers:
        try:
            parsed_number = phonenumbers.parse(phone_number, None)
            
            if is_valid_number(parsed_number):
                formatted_number = phonenumbers.format_number(parsed_number, phonenumbers.PhoneNumberFormat.INTERNATIONAL)
                valid_numbers.append(formatted_number)
            else:
                return False, None  # If not valid number, interrupt and return False
        except NumberParseException as e:
            return False, None  # If parsing Error, interrupt and return False
    
    return True, valid_numbers

def format_phone_information(diz_phone_result, selected_phone):
    logo_dictionary = {'WHATSAPP': 'images/WhatsApp.png',
                       'TELEGRAM': "images/Telegram.png",
                       'PLUTO': 'images/Pluto.png',
                       'CALLAPP': 'images/Callapp.png',
                       'TC': 'images/TC.png',
                       'WEB_COLLECTION': 'images/Web_collection.png'}
    
    possible_attributes = {
        'name': 'Name',
        'nickname': 'Nickname',
        'last_time': 'Last access',
        'status_date': 'Created',
        'status': 'Status',
        'country': 'Country',
        'location': 'Location',
        'type': 'Type',
        'carrier': 'Company',
        'valid': 'Valid',
        'timestamp': 'Timestamp',
        'priority': 'Priority',
        'isSpam': 'Spam',
        'profileTag' : 'Profile Tag',
        'avatar': 'Avatar',
        'profession': 'Profession',
        'firstName': 'Name',
        'lastName': 'Surname',
        'emailAddress': 'Email',
        'address': 'Address',
        'gender': 'Gender',
        'FacebookId': 'Facebook ID'
    }

    sources = [i.lower() for i in list(logo_dictionary.keys())]

    st.markdown(f"<h2 style='text-align: center; white-space: nowrap;'>Associated Phone Profiles to {selected_phone}</h2>", unsafe_allow_html=True)
    selected_phone = re.sub(r'[^\d+]', '', selected_phone) #.replace(' ', '')
    st.session_state['state']['json_output_phone'][selected_phone] = {}
    for j in diz_phone_result[selected_phone]['data']:
        if j!=[]:
            source = next(iter(j))
            if source in sources:
                st.session_state['state']['json_output_phone'][selected_phone][source] = {}
                for key, label in possible_attributes.items():
                    if source == 'pluto':
                        copy_source = j[source][0].copy()
                    else:
                        copy_source = j[source].copy()
                    if key in copy_source:
                        if key in ['status_date', 'last_time', 'timestamp']:
                            date = str(copy_source[key])
                            if len(date) == 13:
                                date = int(date)/1000
                            else:
                                date = int(date)
                            value = datetime.fromtimestamp(date)
                            value = value.strftime('%d/%m/%Y %H:%M:%S')
                        elif key in ['country']:
                            value = copy_source[key]['name']
                        else:
                            value = copy_source[key]

                        st.session_state['state']['json_output_phone'][selected_phone][source][label] = value

    st.session_state['state']['json_output_phone'][selected_phone] = {key.lower(): st.session_state['state']['json_output_phone'][selected_phone][key.lower()] for key in list(logo_dictionary.keys()) if key .lower() in st.session_state['state']['json_output_phone'][selected_phone]}

    for source in st.session_state['state']['json_output_phone'][selected_phone]:
        img_src = ""
        if source.upper() in list(logo_dictionary.keys()):
            img_src =  f"""\n    <img src="data:image/png;base64,{get_image_as_base64(logo_dictionary[source.upper()])}" alt="source" style="width: 24px; height: 24px; margin-right: 10px;">"""  
        expander_html = f"""
        <div style="display: flex; align-items: center;">{img_src}
            <span style="font-size: 24px;">{(' ').join([i.capitalize() for i in source.split('_')])}</span>
        </div>
        """
        
        st.markdown(expander_html, unsafe_allow_html=True)
                        
        with st.expander("**DETAILED INFORMATION**", expanded=True):
            col1, col2 = st.columns([3, 1])

            for label in st.session_state['state']['json_output_phone'][selected_phone][source]:
                if label not in ['Avatar']:
                    with col1:
                        st.write(f"**{label}:** {st.session_state['state']['json_output_phone'][selected_phone][source][label]}")
                else:
                    with col2:
                        if source.upper() not in ['TELEGRAM', 'HIYA']:                        
                            img = st.session_state['state']['json_output_phone'][selected_phone][source][label]
                        else:
                            img_data = base64.b64decode(st.session_state['state']['json_output_phone'][selected_phone][source][label])
                            img = Image.open(BytesIO(img_data))

                        st.image(img, caption=f'{source.capitalize()} Profile Image', use_column_width=True)
    
    img_src = ""
    img_src =  f"""\n    <img src="data:image/png;base64,{get_image_as_base64("images/Json.png")}" alt="source" style="width: 24px; height: 24px; margin-right: 10px;">"""  
    expander_html = f"""
    <div style="display: flex; align-items: center;">{img_src}
        <span style="font-size: 24px;">Raw JSON</span>
    </div>
    """
    
    st.markdown(expander_html, unsafe_allow_html=True)
    
    with st.expander("**DETAILED INFORMATION**", expanded=False):
        st.write(diz_phone_result[selected_phone]['data'])


def retriving_phone_information(phone_numbers):
    for phone_number in phone_numbers:
        st.session_state['input']['diz_phone_result'][phone_number] = send_object(phone_number, type='phone')

def date_handling(value, source):
    try:
        dt = datetime.fromisoformat(value)
        if source == 'pluto':
            return dt.strftime("%d/%m/%Y")
        elif source == 'luna':
            return dt.strftime("%b %Y")
    except Exception:
        pass
    return ''
    
def unique_in_order(lst):
    seen = set()  # To track seen elements
    unique_list = []
    for item in lst:
        if item not in seen:
            unique_list.append(item)  # Add only if not seen
            seen.add(item)  # Mark as seen
    return unique_list

def parse_date(date_str):
    # Adjust the format string to match the format in your data if different
    try:
        return datetime.strptime(date_str, "%b %Y")  # Assuming the date format is day/month/year
    except ValueError:
        return None  # Return None if the date is invalid or empty
    
def process_profile(profile: Dict[str, Any], attributes_map: Dict[str, Union[str, List[str]]], selected_email: str, source_lower: str) -> None:
    """
    Process and print the profile attributes based on the provided mapping.
    
    Args:
        profile (Dict[str, Any]): The profile data.
        attributes_map (Dict[str, Union[str, List[str]]]): Mapping of profile keys to display labels.
    """
    with st.expander("**DETAILED INFORMATION**", expanded=True):
        for key, label in attributes_map.items():
            if key in profile:
                value = profile[key]
                
                # Special handling for date fields
                if key in ['validSince', 'dateOfBirth'] and isinstance(value, str):
                    value = date_handling(value, 'pluto')

                if key == 'url':
                    for index, img in enumerate(value):
                        col1, col2 = st.columns([2, 2])
                        with col1:
                            col1.markdown(
                                f"""
                                <div style="display: flex; align-items: center; height: 300px;">
                                    <p style="font-size:16px; margin: 0;">Profile Image {index+1}</p>
                                </div>
                                """,
                                unsafe_allow_html=True
                            )
                        with col2:
                            st.image(img, use_column_width=True)
                elif isinstance(label, list):
                    display_label, context = label
                    # Example condition based on context; adjust as needed
                    if context == 'emails' and 'emails' in profile:
                        st.write(f"**{display_label}:** {value}")
                        st.session_state['state']['json_output_email'][selected_email][display_label] = value
                else:
                    if source_lower == 'pluto':
                        st.write(f"**{label}:** {value}")
                        st.session_state['state']['json_output_email'][selected_email][label] = value
                    elif source_lower == 'luna':
                        if label not in ['Name', 'Surname', 'Title', 'Organization']:
                          value = unique_in_order(value)
                          value = [x for x in value if x is not None]
                          st.session_state['state']['json_output_email'][selected_email][label] = value
                          for i in value:
                            st.write(i)
                            st.write('-------------------------------')

def format_email_information(diz_email_result: Dict[str, Any], selected_email: str) -> None:
    """
    Processes and displays email profile information for the selected email address.

    Args:
        diz_email_result (Dict[str, Any]): Dictionary containing email data with 'data' key.
        selected_email (str): The email address to display information for.
    """

    # Mapping of sources to their logo image paths
    logo_dictionary = {
        'PLUTO': 'images/Pluto.png',
        'LUNA': 'images/Luna.png',
        # Add more sources and their corresponding images if needed
    }

    # Mapping of data keys to display labels, including all possible attributes
    possible_attributes = {
        'first': 'First Name',
        'firstName': 'First Name',
        'last': 'Last Name',
        'lastName': 'Last Name',
        'entire_name': 'Full Name',
        'fullName': 'Full Name',
        'userName': 'Username',
        'secondName': 'Second Name',
        'secondNameType': 'Second Name Type',
        'middleName': 'Middle Name',
        'gender': 'Gender',
        'dateOfBirth': 'Date of Birth',
        'state': 'State',
        'city': 'City',
        'address': 'Address',
        'country': 'Country',
        'profession': 'Profession',
        'entire_job_description': 'Job History',
        'secondaryCompany': 'Secondary Company',
        'emailAddress': 'Email Address',
        'email': 'Email Address',
        'alternateEmails': 'Alternate Emails',
        'displayInternational': 'Associated Phone',
        'phone': 'Associated Phone',
        'carrier': 'Phone Carrier',
        'type': ['Type', 'emails'],
        'validEmail': 'Valid Email',
        'validSince': ['Valid Since', 'emails'],
        'linkedinUsername': 'LinkedIn Username',
        'facebookUsername': 'Facebook Username',
        'facebookId': 'Facebook ID',
        'linkedinId': 'LinkedIn ID',
        'language': 'Language',
        'user_ip': 'User IP',
        'url': 'URL',
        'site_url': 'Site URL',
        'site': 'Site',
        'geoLoc': 'Geo Location',
        'title': 'Title',
        'organization': 'Organization',
        'score': 'Score',
        'socialMediaProfiles': 'Social Media Profiles',
        'education': 'Education',
        'skills': 'Skills',
        'certifications': 'Certifications',
        'languagesSpoken': 'Languages Spoken',
        'hobbies': 'Hobbies',
        'interests': 'Interests',
    }

    # Define processing functions for each source
    def process_pluto_data(value, possible_attributes, selected_email, source_lower):
        """
        Processes data from 'pluto' source.
        """
        list_of_profiles = value if isinstance(value, list) else []
        for profile_index, profile in enumerate(list_of_profiles):
            st.subheader(f'Profile {profile_index + 1}')
            if not isinstance(profile, dict):
                st.error(f"Invalid profile format: {profile}")
                continue
            process_profile(profile, possible_attributes, selected_email, source_lower)

    def process_luna_data(value, possible_attributes, selected_email, source_lower):
        """
        Processes data from 'luna' source.
        """
        list_of_profiles = [value] if isinstance(value, dict) else []
        if not list_of_profiles:
            st.error("No data available from 'luna'.")
            return

        luna_data = list_of_profiles[0]
        person_data = luna_data.get('person') or next(iter(luna_data.get('possiblePersons', [])), {})
        if not person_data:
            st.error("No person data available from 'luna'.")
            return

        # Process sections like 'names', 'images', and 'jobs'
        for section in ['names', 'images', 'jobs']:
            st.subheader(f'{section.capitalize()} Profile')
            profiles = person_data.get(section, [])
            if not isinstance(profiles, list):
                st.error(f"Invalid profile format for '{section}': {profiles}")
                continue

            if profiles:
                aggregated_data = {}
                # Aggregate values from profiles
                for entry in profiles:
                    for key, val in entry.items():
                        aggregated_data.setdefault(key, []).append(val)

                # Special handling for 'names' and 'jobs' sections
                if section == 'names':
                    first_names = aggregated_data.get('first', [])
                    last_names = aggregated_data.get('last', [])
                    entire_names = [f'{first} {last}' for first, last in zip(first_names, last_names)]
                    aggregated_data['entire_name'] = entire_names

                elif section == 'jobs':
                    entire_job_descriptions = []
                    try:
                        # Sort profiles based on the start date in descending order
                        sorted_profiles = sorted(
                            profiles,
                            key=lambda j: parse_date(date_handling(j.get('dateRange', {}).get('start', ''), 'luna')),
                            reverse=True
                        )
                    except Exception:
                        sorted_profiles = profiles  # Use unsorted profiles if sorting fails

                    for job in sorted_profiles:
                        title = job.get('title', '')
                        organization = job.get('organization', '')
                        date_range = job.get('dateRange', {})
                        if date_range:
                            start_date = date_handling(date_range.get('start', ''), 'luna')
                            end_date = date_handling(date_range.get('end', ''), 'luna')
                        else:
                            start_date = ''
                            end_date = ''
                        job_description = f"""**{title}**\n{organization}\n{start_date} - {end_date}"""
                        entire_job_descriptions.append(job_description)
                    aggregated_data['entire_job_description'] = entire_job_descriptions

                # Process the aggregated data for the current section
                process_profile(aggregated_data, possible_attributes, selected_email, source_lower)
            else:
                st.info(f"No {section} data available.")
    
    # Mapping of source names to their processing functions
    processing_functions = {
        'pluto': process_pluto_data,
        'luna': process_luna_data,
        # Add more sources and their corresponding functions here
    }

    # Retrieve the data list for the selected email
    list_of_data = diz_email_result.get(selected_email, {}).get('data', [])
    if not list_of_data:
        st.write("No data found")
        return

    # Sort data providers based on the defined order in processing_functions
    order_mapping = {key: index for index, key in enumerate(processing_functions.keys())}
    list_of_data_sorted = sorted(
        list_of_data,
        key=lambda d: order_mapping.get(list(d.keys())[0].lower(), float('inf'))
    )

    # Set of recognized sources (lowercased)
    sources = set(processing_functions.keys())

    # Display header with the selected email
    st.markdown(
        f"<h2 style='text-align: center; white-space: nowrap;'>Associated Email Profiles to {selected_email}</h2>",
        unsafe_allow_html=True
    )

    # Initialize the JSON output for the selected email in session state
    st.session_state['state']['json_output_email'][selected_email] = {}

    # Process each data provider in the sorted list
    for data_provider in list_of_data_sorted:
        if not isinstance(data_provider, dict) or not data_provider:
            st.error(f"Invalid data provider format: {data_provider}")
            continue

        # Unpack the source and its corresponding value
        source, value = next(iter(data_provider.items()))
        source_lower = source.lower()

        # Get the logo image for the source if available
        img_src = ""
        if source.upper() in logo_dictionary:
            img_base64 = get_image_as_base64(logo_dictionary[source.upper()])
            img_src =  f"""\n    <img src="data:image/png;base64,{img_base64}" alt="source" style="width: 24px; height: 24px; margin-right: 10px;">"""  

        # Create the header HTML with the source logo and name
        expander_html = f"""
        <div style="display: flex; align-items: center;">{img_src}
            <span style="font-size: 24px;">{source.capitalize()}</span>
        </div>
        """
        st.markdown(expander_html, unsafe_allow_html=True)

        # Check if the source is recognized and has a processing function
        processing_function = processing_functions.get(source_lower)
        if processing_function:
            # Call the processing function
            processing_function(value, possible_attributes, selected_email, source_lower)
        else:
            st.write(f"Unrecognized source: {source_lower}")

def retriving_email_information(emails):
    for email in emails:
        st.session_state['input']['diz_email_result'][email] = send_object(email, type='email')

def save_profile_image(workspace_name, workspace_id, foldername, save_options, client):
    st.session_state['errors']['saving_failed'] = False

    if st.session_state['state']['click_lookup_number']:
        json_name = re.sub(r'[^\d+]', '', st.session_state['input']['phone_choice']) #.replace(' ', '')
        json_string = json.dumps(st.session_state['state']['json_output_phone'][json_name], indent=4)
        clear_states(phonepage_flag=True)
    elif st.session_state['state']['click_lookup_email']:
        json_name = st.session_state['input']['email_choice']
        json_string = json.dumps(st.session_state['state']['json_output_email'][json_name], indent=4)
        clear_states(emailpage_flag=True)
    
    json_bytes = json_string.encode('utf-8')
    byte_stream = BytesIO(json_bytes)

    if not workspace_id:
        original_workspace_ids = [st.session_state['input']['workspaces']]
        if not all([st.session_state['input']['workspaces'].get(workspace, {}).get('os_permission', 0) >= PermissionLevel.WRITE for workspace in original_workspace_ids]):
            st.session_state['errors']['saving_failed'] = True
            return
    with st.spinner("Saving..."):
        # if save_options['save_to_new']:
        new_uid = client.execute(write_file.sync, 
                                workspace_id,
                                workspace_name + "/" + foldername + "/" + json_name + '.json',
                                'application/json', #mime type --> formati per tipo file connessioni internet
                                byte_stream)['os_entity_uid']

def get_image_as_base64(image_path):
    with open(image_path, "rb") as img_file:
        return base64.b64encode(img_file.read()).decode("utf-8")

def render_header(title, image_path):
    image_base64 = get_image_as_base64(image_path)

    st.markdown(
        f"""
        <h2 style='display: flex; align-items: center;'>
            <img src="data:image/png;base64,{image_base64}" style="width:30px; height:30px; margin-right:10px;">
            {title}
        </h2>
        """,
        unsafe_allow_html=True
    )

def render_homepage():
    st.markdown("<h1 style='text-align: center;'>Phone & Email Identifier Lookup</h1>", unsafe_allow_html=True)
    st.markdown("<p style='text-align: center;'>An AI-powered app to search information on a specific phone number or email.</p>", unsafe_allow_html=True)
    st.image("images/homepage_image.png", use_column_width=True)

def render_phonepage():
    if st.session_state['input']['last_phone_choice'] is None:
        with st.spinner("Retrieving information..."):
            st.session_state.phone_info_output = retriving_phone_information(st.session_state['input']['phone_number'])
        format_phone_information(st.session_state['input']['diz_phone_result'], st.session_state['input']['phone_numbers_formatted'][0])
    else:
        format_phone_information(st.session_state['input']['diz_phone_result'], st.session_state['input']['phone_choice'])

def render_emailpage():
    if st.session_state['input']['last_email_choice'] is None:
        with st.spinner("Retrieving information..."):
            st.session_state.email_info_output = retriving_email_information(st.session_state['input']['email_input'])
        format_email_information(st.session_state['input']['diz_email_result'], st.session_state['input']['email_input'][0])
    else:
        format_email_information(st.session_state['input']['diz_email_result'], st.session_state['input']['email_choice'])

def clear_states(homepage_flag=False, phonepage_flag=False, emailpage_flag=False):
    st.session_state['state']['homepage'] = homepage_flag
    st.session_state['state']['phonepage'] = phonepage_flag
    st.session_state['state']['emailpage'] = emailpage_flag

def on_change_radio_phone():
    if st.session_state['state']['click_lookup_email']:
        st.session_state['state']['click_lookup_number'] = True
        st.session_state['state']['click_lookup_email'] = False
        st.session_state['input']['last_phone_choice'] = '-1'
        st.session_state['input']['phone_choice'] = st.session_state[st.session_state['state']['session_number']]
        st.session_state['state']['radio_to_radio'] = True
        st.session_state['state']['radio_to_radio_index'] = st.session_state['input']['phone_numbers_formatted'].index(st.session_state['input']['phone_choice'])
        clear_states(phonepage_flag=True)

def on_change_radio_mail():
    if st.session_state['state']['click_lookup_number']:
        st.session_state['state']['click_lookup_email'] = True
        st.session_state['state']['click_lookup_number'] = False
        st.session_state['input']['last_email_choice'] = '-1'
        st.session_state['input']['email_choice'] = st.session_state[st.session_state['state']['session_mail']]
        st.session_state['state']['radio_to_radio'] = True
        st.session_state['state']['radio_to_radio_index'] = st.session_state['input']['email_input'].index(st.session_state['input']['email_choice'])
        clear_states(emailpage_flag=True)

@impersonating_running_user()
@dev_mode(os.environ.get('OS_DEV_MODE'))
def loop(client=None):
    hide_streamlit_header()
    if st.session_state['input']['workspaces'] is None:
       st.session_state['input']['workspaces'] = get_workspaces(client, st.session_state['input']['workspaces'])
    
    if st.session_state['state']['homepage']:
        entities = fetch_entities_from_context(client)
        render_homepage()
    elif st.session_state['state']['phonepage']:
        render_phonepage()
        clear_states()
    elif st.session_state['state']['emailpage']:
        render_emailpage()
        clear_states()

    with st.sidebar:
        render_header("Phone Numbers", "images/phone-solid_red.png")
        default_phone_value = ''
        if st.session_state['context']['phone_numbers']:
            default_phone_value = '\n'.join(st.session_state['context']['phone_numbers'])
        
        phone_number = st.text_area("Enter one or more comma-separated phone numbers with international prefix", height=150, value = default_phone_value)
        phone_number = phone_number.replace(' ','')

        if st.button("Lookup Phone Numbers", type='primary'):
            if phone_number:
                cleaned_phones = re.sub(r'\s+', ' ', phone_number)
                st.session_state.valid_phone, number_list = validate_phone_number(cleaned_phones)
                if st.session_state.valid_phone:
                    st.session_state['input']['phone_number'] = re.findall(r'\+?\d{1,3}[-.\s]?\d{4,14}', cleaned_phones)
                    for element in number_list:
                        if element not in st.session_state['input']['phone_numbers_formatted']:
                            st.session_state['input']['phone_numbers_formatted'].append(element)
                    st.success(f"Valid phone number(s)!")
                    time.sleep(2)
                    st.session_state['state']['click_lookup_number'] = True
                    st.session_state['state']['session'] += 1
                    st.session_state['state']['session_number'] = f"session_number_{st.session_state['state']['session']}"
                    st.session_state['input']['last_phone_choice'] = None
                    st.session_state['state']['click_lookup_email'] = False
                    st.session_state['state']['radio_to_radio'] = False
                    clear_states(phonepage_flag=True)
                    st.rerun()
                else:
                    st.error(f"One or more invalid phone numbers. Please enter valid phone numbers.")
            else:
                st.warning("Please enter one or more phone numbers.")
        
        if st.session_state['state']['click_lookup_email']:
            index_number = None
        else:
            if st.session_state['state']['radio_to_radio']:
                index_number = st.session_state['state']['radio_to_radio_index']
            else:
                index_number = 0

        st.session_state['input']['phone_choice'] = st.radio("Select a phone number:", 
                                                             st.session_state['input']['phone_numbers_formatted'], 
                                                             key=st.session_state['state']['session_number'], 
                                                             index=index_number,
                                                             on_change=on_change_radio_phone)

        if st.session_state['state']['click_lookup_number']:    
            if st.session_state['input']['last_phone_choice'] is None:
                st.session_state['input']['last_phone_choice'] = st.session_state['input']['phone_choice']
            elif st.session_state['input']['phone_choice'] != st.session_state['input']['last_phone_choice']:
                st.session_state['input']['last_phone_choice'] = st.session_state['input']['phone_choice']
                st.session_state['state']['phonepage'] = True
                st.rerun()
        
        image_path = "images/envelope-regular_red.png"
        image_base64 = get_image_as_base64(image_path)

        st.markdown(
            f"""
            <h2 style='display: flex; align-items: center;'>
                <img src="data:image/png;base64,{image_base64}" style="width:30px; height:30px; margin-right:10px;">
                Email Addresses
            </h2>
            """,
            unsafe_allow_html=True
        )

        default_email_value = ''
        if st.session_state['context']['email_addresses']:
            default_email_value = '\n'.join(st.session_state['context']['email_addresses'])
        
        email_input = st.text_area("Enter one or more comma-separated email addresses", height=150, value = default_email_value)

        if st.button("Lookup Email Addresses", type='primary'):
            if email_input:
                email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
                email_list = re.findall(email_pattern, email_input)               
                if email_list:
                    for element in email_list:
                        if element not in st.session_state['input']['email_input']:
                            st.session_state['input']['email_input'].append(element) 
                    st.success(f"Valid email(s)!")
                    time.sleep(2)
                    st.session_state['state']['click_lookup_email'] = True
                    st.session_state['state']['session'] += 1
                    st.session_state['state']['session_mail'] = f"session_mail_{st.session_state['state']['session']}"
                    st.session_state['input']['last_email_choice'] = None
                    st.session_state['state']['click_lookup_number'] = False
                    st.session_state['state']['radio_to_radio'] = False
                    clear_states(emailpage_flag=True)
                    st.rerun()
                else:
                    st.error('Invalid email. Please enter a valid email.')
            else:
                st.warning("Please enter an email.")
        
        if st.session_state['state']['click_lookup_number']:
            index_mail = None
        else:
            if st.session_state['state']['radio_to_radio']:
                index_mail = st.session_state['state']['radio_to_radio_index']
            else:
                index_mail = 0
        
        st.session_state['input']['email_choice'] = st.radio("Select an email address:", 
                                                             st.session_state['input']['email_input'], 
                                                             key=st.session_state['state']['session_mail'], 
                                                             index=index_mail,
                                                             on_change=on_change_radio_mail)

        if st.session_state['state']['click_lookup_email']:   
            if st.session_state['input']['last_email_choice'] is None:
                st.session_state['input']['last_email_choice'] = st.session_state['input']['email_choice']
            elif st.session_state['input']['email_choice'] != st.session_state['input']['last_email_choice']:
                st.session_state['input']['last_email_choice'] = st.session_state['input']['email_choice']
                st.session_state['state']['emailpage'] = True
                st.rerun()
    
    writable_workspaces = list(filter(lambda x: st.session_state['input']['workspaces'][x]['os_permission'] >= PermissionLevel.WRITE,
                                            st.session_state['input']['workspaces'].keys()))
    if not writable_workspaces:
            st.warning("No workspaces with write permissions are available!")
    else:
        if not st.session_state['state']['homepage']:
            st.session_state['state']['save_options']['what'] = 'Whatsapp profile image'
            st.session_state['errors']['no_workspaces'] = False
            workspace_id = "f91e5c8e-6b0e-487f-9f98-7b5e0db6a205"#"aabb8fb8-411d-4537-9dff-431fb7e57b68" maenza_ws
            foldername = st.text_input("Folderpath", "Extracted/")
            workspace_name = st.session_state['input']['workspaces'][workspace_id]['entity_label']
            st.button("Save JSON", 
                      type="primary", 
                      on_click=lambda: save_profile_image(
                                            workspace_name,
                                            workspace_id,
                                            foldername,
                                            st.session_state['state']['save_options'],
                                            client         
                                        ))

if 'initialized' not in st.session_state:
    initialize()
if st.session_state['initialized']:
    loop()
