import urllib.parse
import webbrowser


# Supported search engines: (URL template, uses_path_encoding)
SEARCH_ENGINES = {
    "google": ("https://www.google.com/search?q={query}", False),
    "youtube": ("https://www.youtube.com/results?search_query={query}", False),
    "spotify": ("https://open.spotify.com/search/{query}", True),
    "github": ("https://github.com/search?q={query}", False)
}


# Encodes the search query and opens it in the user's default browser
def search_web(engine, query):

    query = query.strip()
    if not query:
        print("Nexus: Please provide something to search for.")
        return

    engine_key = engine.strip().lower()
    if engine_key not in SEARCH_ENGINES:
        print(f"Nexus: Unsupported search engine '{engine}'.")
        return

    url_template, use_path_encoding = SEARCH_ENGINES[engine_key]
    encoded_query = (
        urllib.parse.quote(query)
        if use_path_encoding
        else urllib.parse.quote_plus(query)
    )
    url = url_template.format(query=encoded_query)

    try:
        webbrowser.open(url)
        print(f"Nexus: Searching {engine_key.capitalize()} for '{query}'.")
    except Exception as error:
        print("Nexus: Couldn't open the search page.")
        print("Error:", error)


def search_google(query):
    search_web("google", query)


def search_youtube(query):
    search_web("youtube", query)


def search_spotify(query):
    search_web("spotify", query)


def search_github(query):
    search_web("github", query)
