from flask import Flask, render_template, request
import sqlite3
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import numpy as np
from sklearn.cluster import KMeans

app = Flask(__name__)


data = np.array([
    [10, 5],     
    [50, 20],    
    [200, 80]    
])

kmeans = KMeans(n_clusters=3, random_state=0)
kmeans.fit(data)

labels = ["Simple Website", "Medium Website", "Complex Website"]



def init_db():
    with sqlite3.connect('data.db') as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS visits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                page TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()


init_db()



def is_valid_url(url):
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and parsed.netloc



def log_visit(page):
    with sqlite3.connect('data.db') as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT INTO visits (page) VALUES (?)", (page,))
        conn.commit()



def get_total_visits_last_24h():
    with sqlite3.connect('data.db') as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COUNT(*)
            FROM visits
            WHERE timestamp >= datetime('now', '-1 day')
        """)
        return cursor.fetchone()[0]



def get_history():
    with sqlite3.connect('data.db') as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT page
            FROM visits
            ORDER BY timestamp DESC
            LIMIT 5
        """)
        return [row[0] for row in cursor.fetchall()]



def get_internal_popular_link(url):
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        response = requests.get(url, headers=headers, timeout=5)

        soup = BeautifulSoup(response.text, 'html.parser')
        links = soup.find_all('a')

        link_count = {}
        base_domain = urlparse(url).netloc

        for link in links:
            href = link.get('href')
            if not href:
                continue

            full_url = urljoin(url, href)
            parsed = urlparse(full_url)

            if parsed.netloc == base_domain:
                link_count[full_url] = link_count.get(full_url, 0) + 1

        if not link_count:
            return "No internal links found"

        return max(link_count, key=link_count.get)

    except Exception:
        return "Not accessible / Blocked"



def get_website_data(url):
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        response = requests.get(url, headers=headers, timeout=5)

        soup = BeautifulSoup(response.text, 'html.parser')

        title = soup.title.string.strip() if soup.title else "No Title"
        links = len(soup.find_all('a'))
        images = len(soup.find_all('img'))

        return title, links, images

    except Exception:
        return "Invalid or Blocked URL", 0, 0



def classify_website(links, images):
    new_data = np.array([[links, images]])
    cluster = kmeans.predict(new_data)[0]
    return labels[cluster]



@app.route('/')
def home():
    return render_template('index.html', history=get_history())


@app.route('/analyze', methods=['POST'])
def analyze():
    url = request.form['url'].strip()

    if not is_valid_url(url):
        return render_template(
            'result.html',
            url=url,
            title="Invalid URL",
            links=0,
            images=0,
            total_visits=0,
            popular_page="N/A",
            history=get_history(),
            website_type="Unknown"
        )

    log_visit(url)

    title, links, images = get_website_data(url)
    website_type = classify_website(links, images)
    total_visits = get_total_visits_last_24h()
    popular_page = get_internal_popular_link(url)

    return render_template(
        'result.html',
        url=url,
        title=title,
        links=links,
        images=images,
        total_visits=total_visits,
        popular_page=popular_page,
        history=get_history(),
        website_type=website_type
    )



if __name__ == '__main__':
    app.run(debug=True)