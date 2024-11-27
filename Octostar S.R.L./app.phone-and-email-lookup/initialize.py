import os
# from octostar.client import impersonating_launching_user, dev_mode
# from octostar.utils.ontology import query_ontology

REMOTE = True
def runcommand(cmd):
    try:
        os.system(cmd)
    except Exception as e:
        print(e)

def inject_env():
    os.environ['OS_DEV_MODE'] = 'true'
    os.environ["OS_ANCESTOR"] = 'oj-os-ontology-v1-v-tonelli-40b1f'
    os.environ["OS_CURRENT_JOB_NAME"] = 'oj-os-ontology-v1-v-tonelli-40b1f'
    #os.environ["OS_API_ENDPOINT"] = 'https://octostar.octostar-main.saas-dev.octostar.com' \
    #os.environ["OS_API_ENDPOINT"] = 'https://1094.pr.dev.octostar.com/' \
    #os.environ["OS_API_ENDPOINT"] = 'https://demo.octostar.cloud' \
    os.environ["OS_API_ENDPOINT"] = 'https://home.dev.octostar.com' \
        if REMOTE else 'http://127.0.0.1:8088'

    os.environ["OS_APP_NAME"] = 'None'
    os.environ["OS_CURRENT_POD_NAME"] = 'None'
    os.environ["OS_CURRENT_POD_NAMESPACE"] = 'octostar-main'
    os.environ["OS_IS_FRONTEND"] = ''

    os.environ["OS_JWT"] = \
        'eyJ0eXAiOiJKV1QiLCJhbGciOiJFUzI1NiJ9.eyJ0aW1icl9iYXNlX3VybCI6Imh0dHBzOi8vZnVzaW9uLmRldi5vY3Rvc3Rhci5jb20iLCJpZCI6NzI1NiwidXNlcm5hbWUiOiJhLm1hZW56YSIsImVtYWlsIjoiYS5tYWVuemFAb2N0b3N0YXIuY29tIiwicm9sZXMiOlsiQWRtaW4iXSwidGltYnJfdG9rZW5fZW5jIjoiMDRlMjE2YTM5NTMzNjMzNzQzNDZlMjYxMTNjN2JkMDE1OTM1YjQ3MzViYmJkMGM3ZjkxMGM0YjBjMDNjMTE0YjUxNDY4YzJiY2Q5ZTY2NDg0OWJjZTI2ODBkZmRmNmZlYjY4MDlkMTEzZGM4NTE2N2ZhOWI0Mjg3NjcyYjFjNDI2YmI2MzRiZjUzZGZiOWEzODUzYzIzMmM1NTYxNmY5ODZhNTRjYjlhZjE3MDE4ZGUyOTg0MGVlOGNiOTBjNTYzMmQwZGQ2MjhhYTQ0MzliMDU2NWZmMzFkZGQ3ZDIzZDMxMGQ0Y2QzMWZhNzMxMzI4MjA2Y2M0MjUxYjFkNDY3Nzg3NWExODZjZDg0ZTc2OTRiNDU3YzAyZDRjMjQwMzI5YTNjNWU2MWNjZTFjOTUyZGQ3NTdiOWZiZDEyMDE2MWQ3ZjRhMzUyOSIsImFzeW5jX2NoYW5uZWwiOiJkZjIxZWNmMi02MGEzLTQ1MmYtOWZhMy1kODYxZGFmZGFhZGMiLCJzdWIiOjcyNTYsImlhdCI6MTcyOTI1NzY1MCwiZXhwIjoxNzMwNTUzNjUwLCJpc3MiOiJvY3Rvc3Rhcl9wbGF0Zm9ybSJ9.6Natx-zqHFdcH4cBTen1yRFOKA9nzZQbWc0d1r5GXLvhQCjk6OCpWM5W8F_ua7FxjkYtrxlj0ztk8U-VXfjQag'
    os.environ["OS_ONTOLOGY"] = 'os_ontology_v1'
    os.environ["OS_SELF_ARCHIVE"] = \
        'https://ceph.octostar-main.saas-dev.octostar.com/os-ws-data-eaf0363b-72bb-4322-9b0e-980ae72ea636/316a31c9-e057-45e5-a307-58286e6c1312'
    os.environ["OS_USER"] = 'a.maenza'

    print("Env injected.")
#os.environ["OS_API_ENDPOINT"] = 'https://octostar.octostar-main.saas-dev.octostar.com' \

if __name__ == '__main__':
    inject_env()
    runcommand("pip uninstall -y octostar-python-client")
    runcommand("pip cache purge")

    download_endpoint = os.environ["OS_API_ENDPOINT"] 
    runcommand(f"pip install {download_endpoint}/api/octostar/meta/octostar-python-client.tar.gz")

    #runcommand("streamlit run C:\\Users\\ale19\\OneDrive\\Desktop\\ChatGPT_App\\streamlit_app.py")
    #runcommand("streamlit run C:\\Users\\ale19\\OneDrive\\Desktop\\app_risk\\1_🏠_Homepage.py")
    runcommand("streamlit run /home/amaenza/app.phone-and-email-lookup/streamlit_app.py")