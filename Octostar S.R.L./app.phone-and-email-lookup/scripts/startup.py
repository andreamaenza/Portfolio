import os

def runcommand(cmd):
    try:
        os.system(cmd)
    except Exception as e:
        print(e)


def inject_env():
    os.environ["OS_ANCESTOR"] = ''
    # os.environ["OS_API_ENDPOINT"] = 'https://pr-408.octostar.octostar-main.saas-dev.octostar.com'
    os.environ["OS_API_ENDPOINT"] = 'https://home.dev.octostar.com/'
    # os.environ["OS_API_ENDPOINT"] = 'https://demo.octostar.cloud/'
    # Get fresh JWT from https://octostar.octostar-main.saas-dev.octostar.com/api/octostar/meta/whoami
    # os.environ["OS_JWT"] = "JWT_HERE"
    os.environ["OS_JWT"] = "JWT_HERE"
    os.environ["LOCAL_DEV"] = 'True'
    # os.environ["OS_API_ENDPOINT"] = 'http://127.0.0.1:8088/'
    # Get fresh JWT from http://127.0.0.1:8088/api/octostar/meta/whoami
    # os.environ["OS_JWT"] = "JWT_HERE"

    os.environ["OS_APP_NAME"] = 'os-app.app.eaf0363b-72bb-4322-9b0e-980ae72ea636'
    os.environ["OS_CURRENT_POD_NAME"] = 'oj-os-ontology-v1-s-scarduzio-ca927-7chx9'
    os.environ["OS_CURRENT_POD_NAMESPACE"] = 'octostar-main'
    os.environ["OS_IS_FRONTEND"] = ''

    os.environ["OS_ONTOLOGY"] = 'os_ontology_v1'
    os.environ["OS_SELF_ARCHIVE"] = \
        'https://ceph.octostar-main.saas-dev.octostar.com/os-ws-data-eaf0363b-72bb-4322-9b0e-980ae72ea636/316a31c9-e057-45e5-a307-58286e6c1312?X-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Credential=F9VATFE0T88P7DVIGD2X%2F20230807%2Fus-west-1%2Fs3%2Faws4_request&X-Amz-Date=20230807T092704Z&X-Amz-Expires=900&X-Amz-SignedHeaders=host&X-Amz-Signature=b274ee7e8d81b7d70b2c60bfe312d1eefd7feca6eb3f9521c3181949c9dfe3b1'
    os.environ["OS_USER"] = 'vsharma'

    print("Env injected.")
    # RUN A SHELL COMMAND

def reinstall_client():
    runcommand("pip3 uninstall -y octostar-python-client")
    runcommand("pip3 cache purge")
    download_endpoint = os.environ.get('OS_API_ENDPOINT')
    download_endpoint = "https://home.dev.octostar.com/" # "https://octostar.octostar-main.saas-dev.octostar.com/" #"http://localhost:8088"
    runcommand(f"pip3 install {download_endpoint}/api/octostar/meta/octostar-python-client.tar.gz")
    runcommand("pip3 install -r requirements.txt")

if __name__ == '__main__':
    inject_env()
    reinstall_client()
    # runcommand("pip3 install -r requirements.txt")
    from streamlit.web.bootstrap import run

    run(main_script_path='streamlit_app.py', args=[], flag_options={}, is_hello=False)