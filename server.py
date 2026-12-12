import threading
from flask import Flask, request
from flask_cors import CORS
from queue import Empty, Full, Queue
from collections import defaultdict
import time,job
from transformers import AutoTokenizer, AutoModelForCausalLM
from werkzeug.exceptions import TooManyRequests

app = Flask(__name__)
CORS(app, origins=["http://127.0.0.1:5500"])

#GLOABAL VARS
MAX_QUEUE = 100
MAX_BATCH = 4
BATCH_SECONDS = 1.0
REQUEST_TIMEOUT =(MAX_QUEUE / MAX_BATCH + 1) * BATCH_SECONDS * 1.5

lock = threading.Lock()
jobs_queue = Queue(maxsize=MAX_QUEUE)
userIP_to_usrId = defaultdict(int)
user_id,request_id = 0,0

tokenizer = None
server_wide_model_failure = False



@app.route("/serve", methods=["POST"])
def serve():
    # lets ensure we are getting the correct
    
    data = request.get_json(silent=True)
    
    if data == None:
        return "Error: Invalid JSON",400
    if not isinstance(data,dict):
        return "Error: JSON is not a map, invalid format",400
    if "prompt" not in data.keys():
        return "Error: Prompt key does not exist in JSON",400
    if not isinstance(data["prompt"], str) or len(data["prompt"].strip()) == 0 :
        return "Error: Invalid inpute, please input a non empty string",400
    if len(data["prompt"]) > 4000:
        return "Error: Prompt is too long", 400
    
    prompt = data["prompt"]
    response = engine(prompt)
    return response
    

# This is the engine that will coordinate all the requests
def engine(prompt):
    # server wide model failure
    if server_wide_model_failure:
        return "Error: Cannot load model",503
    

    user_id = create_user_id()
    user_job = create_add_job(prompt,user_id)
    job_finished = user_job.ready.wait(timeout=REQUEST_TIMEOUT)
    
    if job_finished == False:
        return "Error: Request took too long", 504

    if server_wide_model_failure:
        return "Error: Cannot load model",503
    

    # Individual Model failure 
    if user_job.batch_failed:
        return "Error: Batch has failed",500
    return user_job.response

    

def create_user_id() -> int:
    with lock:
        if request.remote_addr in userIP_to_usrId:
            given_id = userIP_to_usrId[request.remote_addr]
        else:    
            global user_id 
            user_id += 1
            given_id = user_id
            userIP_to_usrId[request.remote_addr] = user_id
    
        return given_id

def create_add_job(user_prompt,user_id):
    
    with lock:
        global request_id
        request_id += 1
        user_job = job.job(user_id,user_prompt,request_id)

    try:
        jobs_queue.put_nowait(user_job)
        return user_job
    except Full:
        raise TooManyRequests(description="Too many jobs in queue.")



def workload_manager():
    try:
        name = "facebook/opt-125m"
        global model,tokenizer
        tokenizer = AutoTokenizer.from_pretrained(name, padding_side="left")
        model = AutoModelForCausalLM.from_pretrained(name)
    except Exception as e:
        print(e)
        global server_wide_model_failure
        server_wide_model_failure = True

        while jobs_queue.qsize() >= 1:
            work = jobs_queue.get()
            work.ready.set()
        print("No model is working")
        return
        
    max_wait = 0.4
    
    while 1:
        # make a new batch based on time and size
        batch = [jobs_queue.get()]
        deadline = time.time() + max_wait
        
        while len(batch) < MAX_BATCH:
            # add batch while conditions are true exept if we are too big
            # or we run out of time
            remaining = deadline - time.time()
            if remaining <= 0:
                break
            try:
                batch.append(jobs_queue.get(timeout=remaining))
            except Empty:
                break

        if len(batch) >= 1:
            start = time.perf_counter()
            try:
                model_executer(batch)
            except Exception as e:
                # go over the jobs set the errors and set to read
                print(e)
                for failedB in batch:
                    # set the field to error
                    failedB.batch_failed = True
                    failedB.ready.set()
            print(f"batch of {len(batch)} took {time.perf_counter() - start:.2f}s")
                
        

def model_executer(batch):
    print("batch size:", len(batch))

    prompts = [jb.prompt for jb in batch]
    inputs = tokenizer(prompts, padding=True, return_tensors="pt")
    # processes the tokens all at once on forward pass for all prompts, max 30 new chars
    outputs = model.generate(**inputs,max_new_tokens=30,do_sample=True,temperature=0.8)
    new_tokens = outputs[:, inputs["input_ids"].shape[1]:]   # cut off the input columns
    texts = tokenizer.batch_decode(new_tokens, skip_special_tokens=True)
    # now loop over and add the prompts and set them to read
    for jb,txt in zip (batch,texts):
        jb.response = txt
        jb.ready.set()
    
    return



if __name__ == "__main__":
    # run this if running from main
    # start up the async watches
    
    t1 = threading.Thread(target=workload_manager,args=(),daemon=True)
    t1.start()
    app.run(port=5000, debug=False)
    t1.join()