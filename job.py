import threading
class job:
    def __init__(self,prompt,rid):
        self.prompt = prompt
        self.request_id = rid
        self.response : str|None = None
        self.ready = threading.Event()
        self.batch_failed = False
        
        
