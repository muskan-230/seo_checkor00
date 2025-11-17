from flask import Flask, render_template, request
from flask_sqlalchemy import SQLAlchemy
import requests
from bs4 import BeautifulSoup
from datetime import datetime
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = Flask(__name__)

# Database setup
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///seo.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# Database model
class SEOReport(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    url = db.Column(db.String(255), nullable=False)
    title = db.Column(db.String(255))
    meta_description = db.Column(db.String(500))
    meta_keywords = db.Column(db.String(500))
    word_count = db.Column(db.Integer)
    performance_score = db.Column(db.Float)
    seo_score = db.Column(db.Float)
    fcp = db.Column(db.String(50))
    speed_index = db.Column(db.String(50))
    interactive = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

with app.app_context():
    db.create_all()

# Load API key from .env
API_KEY = os.getenv("GOOGLE_PAGESPEED_API_KEY")

# Main website analysis function
def analyze_website(url):
    data = {}

    # On-page SEO analysis using BeautifulSoup
    try:
        response = requests.get(url, timeout=10)
        soup = BeautifulSoup(response.text, 'html.parser')

        data['title'] = soup.title.string if soup.title else "No title found"
        desc = soup.find("meta", attrs={"name": "description"})
        data['meta_description'] = desc["content"] if desc else "No meta description found"
        keywords = soup.find("meta", attrs={"name": "keywords"})
        data['meta_keywords'] = keywords["content"] if keywords else "No keywords found"
        data['word_count'] = len(soup.get_text().split())
    except Exception as e:
        data['seo_error'] = str(e)

    # Google PageSpeed Insights API
    try:
        endpoint = (
            f"https://www.googleapis.com/pagespeedonline/v5/runPagespeed?"
            f"url={url}&strategy=desktop&category=performance&category=seo&"
            f"category=accessibility&category=best-practices&key={API_KEY}"
        )

        r = requests.get(endpoint)
        result = r.json()

        # Debug print — shows what categories PageSpeed returned
        print("🔍 Calling PageSpeed API for:", url)
        print("👉 Endpoint:", endpoint)
        print("✅ Response categories:", result.get('lighthouseResult', {}).get('categories', {}).keys())

        categories = result.get('lighthouseResult', {}).get('categories', {})
        audits = result.get('lighthouseResult', {}).get('audits', {})

        data['performance_score'] = categories.get('performance', {}).get('score', 0) * 100
        data['seo_score'] = categories.get('seo', {}).get('score', 'N/A')
        data['fcp'] = audits.get('first-contentful-paint', {}).get('displayValue', 'N/A')
        data['speed_index'] = audits.get('speed-index', {}).get('displayValue', 'N/A')
        data['interactive'] = audits.get('interactive', {}).get('displayValue', 'N/A')

    except Exception as e:
        data['pagespeed_error'] = str(e)

    return data


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/analyze', methods=['POST'])
def analyze():
    url = request.form['url']
    if not url.startswith('http'):
        url = 'https://' + url

    report = analyze_website(url)

    new_report = SEOReport(
        url=url,
        title=report.get('title'),
        meta_description=report.get('meta_description'),
        meta_keywords=report.get('meta_keywords'),
        word_count=report.get('word_count'),
        performance_score=report.get('performance_score'),
        seo_score=report.get('seo_score') if isinstance(report.get('seo_score'), (int, float)) else 0,
        fcp=report.get('fcp'),
        speed_index=report.get('speed_index'),
        interactive=report.get('interactive')
    )
    db.session.add(new_report)
    db.session.commit()

    return render_template('result.html', report=report, url=url)


@app.route('/history')
def history():
    all_reports = SEOReport.query.order_by(SEOReport.created_at.desc()).all()
    return render_template('history.html', reports=all_reports)


if __name__ == '__main__':
    app.run(debug=True)
