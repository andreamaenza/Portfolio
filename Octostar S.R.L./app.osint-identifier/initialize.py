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
        'eyJ0eXAiOiJKV1QiLCJhbGciOiJFUzI1NiJ9.eyJ0aW1icl9iYXNlX3VybCI6Imh0dHBzOi8vZnVzaW9uLmRldi5vY3Rvc3Rhci5jb20iLCJpZCI6NzI1NiwidXNlcm5hbWUiOiJhLm1hZW56YSIsImVtYWlsIjoiYS5tYWVuemFAb2N0b3N0YXIuY29tIiwicm9sZXMiOlsiQWRtaW4iXSwidGltYnJfdG9rZW5fZW5jIjoiMDRhODUyODExMzhiYjFhOGEzNzE3MWFlMWRiNzhlMjQ2NjUxZDIxZmZiMjUzYTBhMzY0ZDEzMDUzMmI2ZjIxYTNjNGNkNmMyNzg2OTIyODg3Y2MyMjFiMzlhYjRkYjRjMDg2NTNlMmE4OWY1OWZjZjBhOTQyMTBiYTRmZGViMDAzMjMwODg4YjgwODdkNzZiNmYzMjNiOTQxZjg2YjRjMTUzYjc2MDY5OGY2NDAxYzY5MTk5MTVjYmM2Y2M0NTY1NjRmM2NlYTdiN2EzMjU4ZGY0N2RkNjBiYTlkNTdlMzllNTViZmY3MzAxZjBmZGY4MTk4Y2YxYTI4ZGExZGQ0M2RiZjVjZjljNmRmOTcxMjA4YWMxZTcyYTBiMmZhMmEwYjNjYmJmODA4ZjE5ODk3NDZiYzQ5MTI1OTI4MjY5Nzk1MjE0YThkMiIsImFzeW5jX2NoYW5uZWwiOiI2NjIwZjE0My0yYjgwLTQ2N2EtOWY2YS00ZWY1ZTBmZDljNGIiLCJzdWIiOjcyNTYsImlhdCI6MTcyNjQ5MTgyMSwiZXhwIjoxNzI3NzAxNDIxLCJpc3MiOiJvY3Rvc3Rhcl9wbGF0Zm9ybSJ9.tUia1xfCEeqYpuW5J_lxHBlpZpL6iaJPU1auB1y-UpD78bknfTnaRSjYqYblRhwerxV9MbglkAQbxnHCzNZKTA'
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
    runcommand("streamlit run /home/amaenza/app.osint_identifier/streamlit_app.py")