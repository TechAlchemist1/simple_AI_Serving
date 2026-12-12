import threading
class job:
    def __init__(self,uuid,prompt,rid):
        self.user_id = uuid
        self.prompt = prompt
        self.request_id = rid
        self.response = None
        self.ready = threading.Event()
        self.batch_failed = False
        
        
