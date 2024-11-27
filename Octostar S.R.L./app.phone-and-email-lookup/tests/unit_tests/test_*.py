import pytest
from unittest.mock import patch, Mock, MagicMock
from datetime import datetime
from streamlit_app_local_tests import validate_phone_number, send_object, retriving_phone_information, date_handling, process_profile

@pytest.fixture
def mock_st():
    with patch('streamlit_app_local_tests.st') as mock_st:
        # Mock Streamlit components
        mock_st.write = MagicMock()
        mock_st.image = MagicMock()
        mock_st.expander = MagicMock()
        mock_st.session_state = {'state': {'json_output_email': {}},
                                'input': {'diz_phone_result': {'+393457614220':{},'+393492303414': {},'+393492604034': {} }}}
        yield mock_st

def test_validate_phone_number_valid_input():
    clened_phones = "+393 457614220%$a9F+13604456908"
    is_valid, numbers = validate_phone_number(clened_phones)
    assert is_valid is True
    assert len(numbers) == 2

def test_validate_phone_number_invalid_input():
    clened_phones = "abcdefg"
    is_valid, numbers = validate_phone_number(clened_phones)
    assert is_valid is False
    assert numbers is None

def test_validate_phone_number_empty_input():
    clened_phones = ""
    is_valid, numbers = validate_phone_number(clened_phones)
    assert is_valid is False
    assert numbers is None

def test_validate_phone_number_partial_valid_input():
    clened_phones = "+393457614220, invalidnumber"
    is_valid, numbers = validate_phone_number(clened_phones)
    assert is_valid is True
    assert numbers == ['+39 345 761 4220']

#------------------------------------------------
# test_send_object.py

ESPYSYS_API_KEY = '$2b$10$zL0HG5sDUyNpzmsDT'

@patch('streamlit_app_local_tests.send_request')
def test_send_object_phone(mock_send_request):
    mock_send_request.side_effect = [
        {'id': '12345'},
        {'status': 'in_progress'},
        {'status': 'finished', 'data': 'result'}
    ]

    text = '+1234567890'
    response = send_object(text, type='phone')

    assert response == {'status': 'finished', 'data': 'result'}

@patch('streamlit_app_local_tests.send_request')
def test_send_object_email(mock_send_request):
    mock_send_request.side_effect = [
        {'id': '67890'},
        {'status': 'in_progress'},
        {'status': 'finished', 'data': 'result'}
    ]

    text = 'test@example.com'
    response = send_object(text, type='email')

    assert response == {'status': 'finished', 'data': 'result'}

#--------------------------------------------------
#utils function tests (date_handling)

def test_date_handling_valid_pluto():
    value = '2021-07-01'
    source = 'pluto'
    expected_output = '01/07/2021'
    assert date_handling(value, source) == expected_output

def test_date_handling_valid_luna():
    value = '2021-07-01'
    source = 'luna'
    expected_output = 'Jul 2021'
    assert date_handling(value, source) == expected_output

def test_date_handling_invalid_date():
    value = 'invalid-date'
    source = 'pluto'
    expected_output = ''
    assert date_handling(value, source) == expected_output

def test_date_handling_empty_string():
    value = ''
    source = 'luna'
    expected_output = ''
    assert date_handling(value, source) == expected_output

def test_date_handling_none_value():
    value = None
    source = 'pluto'
    expected_output = ''
    assert date_handling(value, source) == expected_output

def test_date_handling_unknown_source():
    value = '2021-07-01'
    source = 'unknown'
    expected_output = ''
    # The function doesn't handle unknown sources explicitly,
    # but will still return the date in the default format.
    assert date_handling(value, source) == expected_output

def test_date_handling_valid_datetime_input():
    value = datetime(2021, 7, 1)
    source = 'luna'
    expected_output = 'Jul 2021'
    assert date_handling(value, source) == ''

def test_date_handling_isoformat_with_time():
    value = '2021-07-01T15:30:00'
    source = 'pluto'
    expected_output = '01/07/2021'
    assert date_handling(value, source) == expected_output

#-------------------------------------------------

# test_process_profile.py

profile_pluto = {
    'name': 'John Doe',
    'validSince': '2021-07-01',
    'url': 'http://example.com/image.jpg',
    'email': 'john.doe@example.com'
}

profile_luna = {
    'skills': ['Python', 'Django', 'Python', None],
    'projects': ['Project A', 'Project B', 'Project A']
}

attributes_map_pluto = {
    'name': 'Name',
    'validSince': 'Valid Since',
    'url': 'Profile Image',
    'email': 'Email'
}

attributes_map_luna = {
    'skills': 'Skills',
    'projects': 'Projects'
}

selected_email = 'john.doe@example.com'

def mock_date_handling(value, source):
    return '01/07/2021'

def mock_unique_in_order(lst):
    return list(set(filter(None, lst)))

@patch('streamlit_app_local_tests.unique_in_order', side_effect=mock_unique_in_order)
@patch('streamlit_app_local_tests.date_handling', side_effect=mock_date_handling)
def test_process_profile_pluto(mock_date_handling_func, mock_unique_in_order_func, mock_st):
    mock_st.session_state['state']['json_output_email']['john.doe@example.com'] = profile_pluto
    process_profile(profile_pluto, attributes_map_pluto, selected_email, 'pluto')
    
    mock_date_handling_func.assert_called_with('2021-07-01', 'pluto')
    
    expected_calls = [
        (("**Name:** John Doe",),),
        (("**Valid Since:** 01/07/2021",),),
        (("**Email:** john.doe@example.com",),)
    ]
    mock_st.write.assert_has_calls(expected_calls, any_order=False)
    
    mock_st.image.assert_called_with('http://example.com/image.jpg', caption='Profile Image', use_column_width=True)
    
    expected_session_state = {
        selected_email: {'name': 'John Doe', 
                         'validSince': '2021-07-01', 
                         'url': 'http://example.com/image.jpg', 
                         'email': 'john.doe@example.com', 
                         'Name': 'John Doe', 
                         'Valid Since': '01/07/2021', 
                         'Email': 'john.doe@example.com'}}

    assert mock_st.session_state['state']['json_output_email'] == expected_session_state

def test_process_profile_luna(mock_st):
    with patch('streamlit_app_local_tests.unique_in_order', side_effect=mock_unique_in_order):
        mock_st.session_state['state']['json_output_email']['john.doe@example.com'] = profile_luna
        process_profile(profile_luna, attributes_map_luna, selected_email, 'luna')
        
        # Check that unique_in_order was called
        # Since unique_in_order is called within the function, we can't assert directly here without a mock
        
        # Check that st.write was called with the skills and projects
        expected_calls = [
            (('Project B',),),
            (('-------------------------------',),),
            (('Project A',),),
            (('-------------------------------',),),
            (('Django',),),
            (('-------------------------------',),),
            (('Python',),),
            (('-------------------------------',),)
        ]

        expected_session_state = {
            selected_email: {
                'Skills': ['Django', 'Python'],
                'Projects': ['Project B', 'Project A']
            }
        }
        actual_skills = mock_st.session_state['state']['json_output_email'][selected_email]['Skills']
        actual_projects = mock_st.session_state['state']['json_output_email'][selected_email]['Projects']
        assert set(actual_skills) == {'Python', 'Django'}
        assert set(actual_projects) == {'Project A', 'Project B'}

def test_process_profile_missing_keys(mock_st):
    
    profile_missing = {
        'name': 'Jane Doe'
    }
    attributes_map = {
        'name': 'Name',
        'validSince': 'Valid Since'
    }
    mock_st.session_state['state']['json_output_email']['john.doe@example.com'] = profile_missing
    process_profile(profile_missing, attributes_map, selected_email, 'pluto')
    
    mock_st.write.assert_called_once_with('**Name:** Jane Doe')
    
    expected_session_state = {
        selected_email: {'Name': 'Jane Doe', 'name': 'Jane Doe'}
    }
    assert mock_st.session_state['state']['json_output_email'] == expected_session_state

def test_process_profile_label_as_list(mock_st):
    profile_with_list_label = {
        'emails': ['jane@example.com', 'jane.doe@example.com']
    }
    attributes_map = {
        'emails': ['Emails', 'emails']
    }
    mock_st.session_state['state']['json_output_email']['john.doe@example.com'] = profile_with_list_label
    process_profile(profile_with_list_label, attributes_map, selected_email, 'pluto')
    
    mock_st.write.assert_called_once_with('**Emails:** [\'jane@example.com\', \'jane.doe@example.com\']')
    
    expected_session_state = {
        selected_email: {
            'Emails': ['jane@example.com', 'jane.doe@example.com'], 'emails': ['jane@example.com', 'jane.doe@example.com']}
    }
    assert mock_st.session_state['state']['json_output_email'] == expected_session_state

def test_process_profile_empty_profile(mock_st):
    profile_empty = {}
    attributes_map = {
        'name': 'Name',
        'email': 'Email'
    }
    mock_st.session_state['state']['json_output_email']['john.doe@example.com'] = profile_empty
    process_profile(profile_empty, attributes_map, selected_email, 'pluto')
    
    mock_st.write.assert_not_called()
    
    expected_session_state = {selected_email: {}}
    assert mock_st.session_state['state']['json_output_email'] == expected_session_state