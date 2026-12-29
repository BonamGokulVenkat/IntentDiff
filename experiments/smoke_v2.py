"""Start the V2 package on a separate local port and exercise its API."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(".cache/intentdiff-v2-space").resolve()))
from gradio_client import Client
import app

demo = app.build()
try:
    _,url,_ = demo.launch(server_port=7892,prevent_thread_lock=True,css=app.CSS,share=False)
    client = Client(url,verbose=False)
    for sample,expected in zip(app.examples(),("approved","rejected","paused")):
        result = client.predict(*(sample[k] for k in app.FIELDS),api_name="/check_release")
        assert "Release "+expected in result
        if expected=="rejected":
            assert all(k in result for k in ("DROPPED","POLARITY_FLIPPED","Carry","Pro","Slim"))
    for text,expected in [("blue mug","approved"),("red mug","rejected"),
                          ("blue torch","rejected"),("xylotex blue mug","paused")]:
        result = client.predict("blue mug","blue mug",text,api_name="/check_release")
        assert "Release "+expected in result
    print("7 V2 API checks passed")
finally:
    demo.close()
