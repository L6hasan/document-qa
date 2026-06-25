import streamlit as st
from openai import OpenAI
import requests
import time
import uuid

# Pendo server-side tracking configuration.
PENDO_TRACK_URL = "https://data.pendo.io/data/track"
PENDO_INTEGRATION_KEY = "ba00b994-5374-489a-bad3-24ce697bea5b"

# Generate a persistent visitor ID for this Streamlit session.
if "pendo_visitor_id" not in st.session_state:
    st.session_state.pendo_visitor_id = str(uuid.uuid4())


def pendo_track(event_name, properties=None):
    """Send a server-side track event to Pendo."""
    try:
        requests.post(
            PENDO_TRACK_URL,
            json={
                "type": "track",
                "event": event_name,
                "visitorId": st.session_state.pendo_visitor_id,
                "accountId": "system",
                "timestamp": int(time.time() * 1000),
                "properties": properties or {},
            },
            headers={
                "Content-Type": "application/json",
                "x-pendo-integration-key": PENDO_INTEGRATION_KEY,
            },
            timeout=5,
        )
    except Exception:
        pass


# Show title and description.
st.title("📄 Document question answering")
st.write(
    "Upload a document below and ask a question about it – GPT will answer! "
    "To use this app, you need to provide an OpenAI API key, which you can get [here](https://platform.openai.com/account/api-keys). "
)

# Ask user for their OpenAI API key via `st.text_input`.
# Alternatively, you can store the API key in `./.streamlit/secrets.toml` and access it
# via `st.secrets`, see https://docs.streamlit.io/develop/concepts/connections/secrets-management
openai_api_key = st.text_input("OpenAI API Key", type="password")
if not openai_api_key:
    st.info("Please add your OpenAI API key to continue.", icon="🗝️")
else:

    # Track API key submission once per session.
    if not st.session_state.get("pendo_api_key_tracked"):
        pendo_track("api_key_submitted", {
            "key_provided": True,
        })
        st.session_state.pendo_api_key_tracked = True

    # Create an OpenAI client.
    client = OpenAI(api_key=openai_api_key)

    # Let the user upload a file via `st.file_uploader`.
    uploaded_file = st.file_uploader(
        "Upload a document (.txt or .md)", type=("txt", "md")
    )

    # Track document upload (once per unique file).
    if uploaded_file:
        current_file_key = f"{uploaded_file.name}_{uploaded_file.size}"
        if st.session_state.get("pendo_tracked_file") != current_file_key:
            file_content = uploaded_file.read().decode()
            uploaded_file.seek(0)
            pendo_track("document_uploaded", {
                "file_name": uploaded_file.name,
                "file_type": uploaded_file.name.rsplit(".", 1)[-1],
                "file_size_bytes": uploaded_file.size,
                "document_length_chars": len(file_content),
            })
            st.session_state.pendo_tracked_file = current_file_key

    # Ask the user for a question via `st.text_area`.
    question = st.text_area(
        "Now ask a question about the document!",
        placeholder="Can you give me a short summary?",
        disabled=not uploaded_file,
    )

    if uploaded_file and question:

        # Process the uploaded file and question.
        document = uploaded_file.read().decode()
        messages = [
            {
                "role": "user",
                "content": f"Here's a document: {document} \n\n---\n\n {question}",
            }
        ]

        # Generate an answer using the OpenAI API.
        stream = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=messages,
            stream=True,
        )

        # Stream the response to the app using `st.write_stream`.
        st.write_stream(stream)

        # Track question answered (once per unique question+document pair).
        qa_key = f"{uploaded_file.name}_{hash(question)}"
        if st.session_state.get("pendo_tracked_qa") != qa_key:
            pendo_track("question_answered", {
                "question_length_chars": len(question),
                "document_length_chars": len(document),
                "file_type": uploaded_file.name.rsplit(".", 1)[-1],
                "file_name": uploaded_file.name,
                "model_used": "gpt-3.5-turbo",
                "response_streamed": True,
            })
            st.session_state.pendo_tracked_qa = qa_key
