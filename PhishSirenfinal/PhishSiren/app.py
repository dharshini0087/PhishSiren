from flask import Flask, redirect, request, session, url_for, render_template
import joblib
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
import os
import html
import base64
import re

app = Flask(__name__)
app.secret_key = 'deekshitha_kalyan_1612'

# Load trained model and vectorizer
model = joblib.load("spam_model.pkl")
vectorizer = joblib.load("vectorizer.pkl")
test_vector = vectorizer.transform(["Free money now!!!"])
print("Test prediction:", model.predict(test_vector))  # Expecting 0 for spam

# Google OAuth setup
os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"
CLIENT_SECRETS_FILE = "credentials.json"
SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/login")
def login():
    flow = Flow.from_client_secrets_file(
        CLIENT_SECRETS_FILE,
        scopes=SCOPES,
        redirect_uri=url_for('callback', _external=True)
    )
    auth_url, _ = flow.authorization_url(prompt='consent')
    return redirect(auth_url)

@app.route("/callback")
def callback():
    flow = Flow.from_client_secrets_file(
        CLIENT_SECRETS_FILE,
        scopes=SCOPES,
        redirect_uri=url_for('callback', _external=True)
    )
    flow.fetch_token(authorization_response=request.url)
    credentials = flow.credentials
    session['credentials'] = credentials_to_dict(credentials)
    return redirect(url_for('scan_mails'))

@app.route("/scan_mails")
def scan_mails():
    creds_dict = session['credentials']
    creds = Credentials(**creds_dict)

    service = build('gmail', 'v1', credentials=creds)
    result = service.users().messages().list(userId='me', maxResults=5).execute()
    messages = result.get('messages', [])

    spam_predictions = []
    def clean_html(text):
        clean = re.compile("<.*?>")
        return re.sub(clean, "", text)

    for msg in messages:
        msg_data = service.users().messages().get(userId='me', id=msg['id']).execute()
        payload = msg_data.get("payload", {})
        parts = payload.get("parts", [])
        body_text = ""
        snippet = msg_data.get('snippet', '')

        for part in parts:
            if part.get("mimeType") == "text/plain":
                data = part.get("body", {}).get("data", "")
                if data:
                    decoded = base64.urlsafe_b64decode(data).decode("utf-8")
                    body_text = html.unescape(decoded)
                    break

        if not body_text:
            body_text = clean_html(snippet)  

        # ✅ Use body_text instead of snippet for prediction
        vectorized_body = vectorizer.transform([body_text])
        print("\n--- Email Debug Info ---")
        print("Raw body text:", body_text[:300])
        print("Snippet used for prediction:", snippet[:300])

        vectorized_snippet = vectorizer.transform([snippet])
        print("Vectorized shape:", vectorized_snippet.shape)

        prediction = model.predict(vectorized_snippet)[0]
        print("Model prediction:", prediction)  # 0 = spam, 1 = ham

        prediction = model.predict(vectorized_body)[0]  # 0 = spam, 1 = ham
        label = "Spam" if prediction == 0 else "Ham"

        spam_predictions.append((body_text[:200], label))
        print("Prediction:", prediction)

    return render_template('results.html', results=spam_predictions)


def credentials_to_dict(creds):
    return {
        'token': creds.token,
        'refresh_token': creds.refresh_token,
        'token_uri': creds.token_uri,
        'client_id': creds.client_id,
        'client_secret': creds.client_secret,
        'scopes': creds.scopes
    }

if __name__ == "__main__":
    app.run(debug=True)
