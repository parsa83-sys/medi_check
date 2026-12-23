import os, tempfile

os.environ["MEDICHECK_DATA"] = tempfile.mkdtemp(prefix="mc-tests-")
os.environ["DEMO_MODE"] = "1"
os.environ["DEMO_PASSWORD"] = "Testing-only-42!"
os.environ.pop("DATABASE_URL", None)
