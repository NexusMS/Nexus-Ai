import core.intent_recognition as ir
ir.ask_ai = lambda p: '{"intent": "general_question", "target": "x"}'
ir.recognize_intent("What is RAM used for?")      # expect general_question
ir.recognize_intent("what is my ram usage")       # expect system_info / ram
ir.recognize_intent("what programs are open")     # expect system_info / processes
ir.recognize_intent("Create a folder on my PC.")  # expect general_question (the fake AI answered, so it was NOT 'full')
ir.recognize_intent("tell me about my computer")  # expect system_info / full
def boom(p): raise TimeoutError()
ir.ask_ai = boom
ir.recognize_intent("tell me something about physics")  # expect {'intent': 'unknown', 'target': ''}