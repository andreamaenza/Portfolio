import pytest
from unittest.mock import patch, Mock
import requests

# The function to test
def send_request(url, headers, type='GET', body=None):
    try:
        if type == 'GET':
            response = requests.get(url, headers=headers)
        elif type == 'POST':
            response = requests.post(url, headers=headers, json=body)
        return response.json()
    except requests.RequestException as e:
        print(f"An error occurred: {e}")

# Optimized unit tests using pytest
@pytest.mark.parametrize("method, mock_method, expected_json, body", [
    ('GET', 'requests.get', {'key': 'value'}, None),
    ('POST', 'requests.post', {'success': True}, {'data': 'test'}),
])
def test_send_request_success(method, mock_method, expected_json, body):
    with patch(mock_method) as mock_func:
        # Set up the mock response
        mock_response = Mock()
        mock_response.json.return_value = expected_json
        mock_func.return_value = mock_response

        # Call the function
        url = 'http://example.com/api'
        headers = {'Authorization': 'Bearer token'}
        result = send_request(url, headers, type=method, body=body)

        # Assertions
        assert result == expected_json
        if method == 'GET':
            mock_func.assert_called_once_with(url, headers=headers)
        elif method == 'POST':
            mock_func.assert_called_once_with(url, headers=headers, json=body)

@pytest.mark.parametrize("method, mock_method, body", [
    ('GET', 'requests.get', None),
    ('POST', 'requests.post', {'data': 'test'}),
])
def test_send_request_exception(method, mock_method, body, capsys):
    with patch(mock_method) as mock_func:
        # Set up the mock to raise an exception
        mock_func.side_effect = requests.RequestException('Test exception')

        # Call the function
        url = 'http://example.com/api'
        headers = {'Authorization': 'Bearer token'}

        result = send_request(url, headers, type=method, body=body)

        # Assertions
        assert result is None
        if method == 'GET':
            mock_func.assert_called_once_with(url, headers=headers)
        elif method == 'POST':
            mock_func.assert_called_once_with(url, headers=headers, json=body)
        captured = capsys.readouterr()
        assert "An error occurred: Test exception" in captured.out