from flask import Flask, render_template, request, jsonify # pyright: ignore[reportMissingImports]
from mastodon import Mastodon # pyright: ignore[reportMissingImports]
from textblob import TextBlob # pyright: ignore[reportMissingImports]
import config
import re

app = Flask(__name__)

# Initialize Mastodon client
mastodon = Mastodon(
    access_token=config.MASTODON_ACCESS_TOKEN,
    api_base_url=config.MASTODON_BASE_URL
)

# Store results in memory (in a real app, you'd use a database)
cached_results = {}

def analyze_sentiment(text):
    """Analyze sentiment polarity and classify it."""
    analysis = TextBlob(text)
    polarity = analysis.sentiment.polarity
    if polarity > 0:
        sentiment = "Positive"
    elif polarity < 0:
        sentiment = "Negative"
    else:
        sentiment = "Neutral"
    return sentiment, polarity

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/analyze")
def analyze():
    keyword = request.args.get("keyword", "")
    page = int(request.args.get("page", 1))  # Default to page 1
    per_page = 10  # Always show 10 results per page
    
    if not keyword:
        return jsonify({"results": [], "total": 0, "page": 1, "total_pages": 0})

    # Check if we already have results for this keyword
    cache_key = keyword.lower()
    
    if cache_key not in cached_results:
        # First time searching this keyword - fetch from Mastodon
        all_results = []
        try:
            # Fetch more posts to have enough for multiple pages
            toots = mastodon.timeline_hashtag(keyword, limit=50)  # Get 50 posts

            for toot in toots:
                content = toot["content"]
                # Remove HTML tags from Mastodon content
                clean_content = re.sub(r"<[^>]*>", "", content)

                # Skip empty posts
                if not clean_content.strip():
                    continue

                sentiment, polarity = analyze_sentiment(clean_content)
                all_results.append({
                    "user": toot["account"]["username"],
                    "text": clean_content,
                    "sentiment": sentiment,
                    "polarity": round(polarity, 2)
                })
                
            # Store in cache
            cached_results[cache_key] = all_results
            
        except Exception as e:
            return jsonify({"error": str(e)})
    
    # Get cached results
    all_results = cached_results.get(cache_key, [])
    total_results = len(all_results)
    
    # Calculate pagination
    total_pages = (total_results + per_page - 1) // per_page  # Ceiling division
    
    # Make sure page number is valid
    if page < 1:
        page = 1
    elif page > total_pages:
        page = total_pages if total_pages > 0 else 1
    
    # Get results for current page
    start_index = (page - 1) * per_page
    end_index = start_index + per_page
    page_results = all_results[start_index:end_index]
    
    return jsonify({
        "results": page_results,
        "total": total_results,
        "page": page,
        "total_pages": total_pages,
        "per_page": per_page
    })

# Optional: Clear cache endpoint (useful for testing)
@app.route("/clear_cache")
def clear_cache():
    global cached_results
    cached_results.clear()
    return jsonify({"message": "Cache cleared"})

if __name__ == "__main__":
    app.run(debug=True)