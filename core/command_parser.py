def normalize_command(command):

    command = command.lower()
    command = command.strip()

    # Remove punctuation
    for symbol in "?!.,":

        command = command.replace(symbol, "")

    # Split sentence into individual words
    words = command.split()

    # Words that don't affect the actual command
    unnecessary_words = [
        "please",
        "can",
        "you",
        "could",
        "would",
        "for",
        "me"
    ]

    # Remove unnecessary words
    filtered_words = []

    for word in words:

        if word not in unnecessary_words:
            filtered_words.append(word)

    # Combine words into a sentence
    command = " ".join(filtered_words)

    return command