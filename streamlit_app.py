import streamlit as st
import streamlit.components.v1 as components
from openai import OpenAI
import uuid
import json

PENDO_AGENT_ID = "vhReyyLsx7XAuDDadY_eBiWT6pc"

if "conversation_id" not in st.session_state:
    st.session_state.conversation_id = str(uuid.uuid4())


def track_agent(event_type, metadata):
    js_metadata = json.dumps(metadata)
    components.html(
        f"""<script>
        var pendo = (window.parent && window.parent.pendo) || window.pendo;
        if (pendo && pendo.trackAgent) {{
            pendo.trackAgent("{event_type}", {js_metadata});
        }}
        </script>""",
        height=0,
    )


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

    # Create an OpenAI client.
    client = OpenAI(api_key=openai_api_key)

    # Let the user upload a file via `st.file_uploader`.
    uploaded_file = st.file_uploader(
        "Upload a document (.txt or .md)", type=("txt", "md")
    )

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

        # Track user prompt
        prompt_message_id = str(uuid.uuid4())
        track_agent("prompt", {
            "agentId": PENDO_AGENT_ID,
            "conversationId": st.session_state.conversation_id,
            "messageId": prompt_message_id,
            "content": question,
            "suggestedPrompt": False,
            "fileUploaded": uploaded_file is not None,
        })

        # Generate an answer using the OpenAI API.
        stream = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=messages,
            stream=True,
        )

        # Stream the response to the app using `st.write_stream`.
        response_text = st.write_stream(stream)

        # Track agent response after streaming completes
        track_agent("agent_response", {
            "agentId": PENDO_AGENT_ID,
            "conversationId": st.session_state.conversation_id,
            "messageId": str(uuid.uuid4()),
            "content": str(response_text),
            "modelUsed": "gpt-3.5-turbo",
        })
