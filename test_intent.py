
from core.intent_recognition import recognize_intent

while True:

    user_input = input("\nYou: ")

    if user_input.lower() == "exit":
        break

    result = recognize_intent(user_input)

    print("Nexus:", result)
