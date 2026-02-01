import sys
import os
import uuid
from datetime import datetime, timezone
import json

# Add app to path
sys.path.append(os.getcwd())

from app.schemas.message import MessageResponse

def verify_serialization():
    print("Verifying Timestamp Serialization...")
    
    # Create a dummy message object with aware datetime
    now_aware = datetime.now(timezone.utc)
    
    msg_data = {
        "id": uuid.uuid4(),
        "sender_id": uuid.uuid4(),
        "receiver_id": uuid.uuid4(),
        "content": "Test",
        "is_read": False,
        "created_at": now_aware
    }
    
    # Validate with Pydantic
    model = MessageResponse(**msg_data)
    
    # Serialize to JSON (using model_dump_json or json() depending on pydantic version)
    # Trying v2 first, fallback to v1
    try:
        json_output = model.model_dump_json()
    except AttributeError:
        json_output = model.json()
        
    print(f"Serialized output: {json_output}")
    
    # Check for timezone info
    data = json.loads(json_output)
    ts_str = data["created_at"]
    
    print(f"Timestamp string: {ts_str}")
    
    if "Z" in ts_str or "+00:00" in ts_str or "+0000" in ts_str:
        print("PASS: Timezone info present")
    else:
        print("FAIL: Timezone info missing!")
        sys.exit(1)

if __name__ == "__main__":
    verify_serialization()
