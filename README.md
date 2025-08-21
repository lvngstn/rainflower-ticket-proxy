Invoke-Expression (poetry env activate)
gcloud auth application-default login
uvicorn api.main:app --reload