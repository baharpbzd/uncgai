from openai import OpenAI
import streamlit as st
import pandas as pd
import datetime
from io import BytesIO
import numpy as np
from PIL import Image
import random
import hmac
import hashlib
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier
import matplotlib.pyplot as plt
import PyPDF2


# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="Generative AI Learning Lab",
    page_icon="🎓",
    initial_sidebar_state="expanded",
    layout="wide"
)


# =========================================================
# SESSION STATE
# =========================================================

if "theme" not in st.session_state:
    st.session_state.theme = "Light"

if "interactions" not in st.session_state:
    st.session_state.interactions = []

if "messages" not in st.session_state:
    st.session_state.messages = []


# =========================================================
# SHARED CONFIGURATION
st.markdown("""<style>
.block-container {max-width: 1100px; padding-top: 5rem; padding-bottom: 3rem;}
[data-testid="stSidebar"] {border-right: 1px solid #d9e0e8;}
</style>""", unsafe_allow_html=True)

def instructor_key():
    return str(st.secrets.get("OPENAI_API_KEY", "")).strip()

# Shared classroom gate; not individual authentication.
if not st.session_state.get("authorized"):
    st.title("Generative AI Learning Lab")
    code = st.text_input("Class access code", type="password")
    if st.button("Enter learning lab", type="primary"):
        expected = str(st.secrets.get("CLASS_ACCESS_CODE", ""))
        if expected and hmac.compare_digest(code, expected):
            st.session_state.authorized = True
            st.rerun()
        else:
            st.error("Invalid access code or instructor setup incomplete.")
    st.stop()

# CONSTANTS
# =========================================================

MAX_TEXT_LENGTH = 3000


# =========================================================
# HELPER FUNCTIONS
# =========================================================

def truncate_text(text, max_words=MAX_TEXT_LENGTH):

    words = text.split()

    if len(words) > max_words:
        return (
            " ".join(words[:max_words])
            + "...\n\n[Text truncated due to length]"
        )

    return text


def save_interaction(student_name, prompt, response):

    timestamp = datetime.datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    st.session_state.interactions.append(
        {
            "Timestamp": timestamp,
            "Student Name": student_name,
            "Module": st.session_state.nav,
            "Prompt": prompt,
            "AI Response": response
        }
    )


def generate_excel():

    df = pd.DataFrame([r for r in st.session_state.interactions if r["Module"] == st.session_state.nav])

    output = BytesIO()

    with pd.ExcelWriter(
        output,
        engine="xlsxwriter", engine_kwargs={"options": {"strings_to_formulas": False, "strings_to_urls": False}}
    ) as writer:

        df.to_excel(
            writer,
            index=False,
            sheet_name="Interactions"
        )

    return output.getvalue()


def extract_text_from_pdf(uploaded_pdf):

    try:

        pdf_reader = PyPDF2.PdfReader(uploaded_pdf)

        text = "\n".join(
            [
                page.extract_text()
                for page in pdf_reader.pages
                if page.extract_text()
            ]
        )

        if text.strip():
            return text

        return "No readable text found in PDF."

    except Exception as e:

        return f"Error extracting text from PDF: {str(e)}"


# =========================================================
# OPENAI API FUNCTION
# =========================================================

def fetch_ai_response(
    api_key,
    prompt,
    model="gpt-6-luna",
    max_tokens=1000,
    system_prompt=None,
    temperature=None
):

    if not api_key:
        raise ValueError("No OpenAI API key was provided.")

    if st.session_state.get("api_calls", 0) >= 40:
        raise ValueError("Session request limit reached.")
    client = OpenAI(api_key=api_key, max_retries=0, timeout=60)

    if system_prompt:

        full_input = [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": prompt
            }
        ]

    else:

        full_input = prompt

    request_args = {
        "model": model,
        "input": full_input,
        "max_output_tokens": max_tokens,
        "reasoning": {"effort": "none"},
        "store": False
    }

    # Temperature is optional so other pages keep their existing behavior.
    # The Fine-Tuning activity supplies it explicitly for the classroom experiment.
    if temperature is not None:
        request_args["temperature"] = temperature

    if len(str(full_input).encode("utf-8")) > 32000:
        raise ValueError("Input exceeds classroom size limit.")
    st.session_state.api_calls = st.session_state.get("api_calls", 0) + 1
    with st.spinner("Generating AI response..."):
        response = client.responses.create(**request_args)
    usage = response.usage
    if usage:
        rates = {"gpt-6-luna": (0.1, 0.5), "gpt-6.1-terra": (1, 5)}
        a, b = rates[model]
        st.session_state.setdefault("usage", []).append({"Module": st.session_state.nav, "Model": model, "Input tokens": usage.input_tokens, "Output tokens": usage.output_tokens, "Estimated USD": (a*usage.input_tokens+b*usage.output_tokens)/1e6})

    if not response.output_text:
        raise ValueError(
            "The model returned an empty response."
        )

    return response.output_text.strip()


# =========================================================
# FRIENDLY API ERROR HANDLER
# =========================================================

def display_api_error(error):
    status = getattr(error, "status_code", None)
    code = getattr(error, "code", None)
    if isinstance(error, ValueError) and str(error) in ("Session request limit reached.", "No OpenAI API key was provided."):
        st.warning(str(error))
        return
    messages = {
        400: "The API rejected the request parameters.",
        401: "OpenAI rejected the API credentials.",
        403: "The API project or key lacks the required permissions.",
        404: "The requested model or resource is unavailable.",
        429: "API quota or rate limit reached.",
        500: "OpenAI encountered a server error.",
        503: "OpenAI is temporarily unavailable.",
    }
    st.error(messages.get(status, "The AI request could not be completed."))
    with st.expander("Safe diagnostic details", expanded=True):
        st.write("HTTP status:", status if isinstance(status, int) else "Unavailable")
        st.write("Exception type:", type(error).__name__)
        known_codes = {"invalid_api_key", "insufficient_quota", "model_not_found", "rate_limit_exceeded", "unsupported_parameter", "invalid_request_error", "missing_scope", "invalid_value", "unsupported_value", "context_length_exceeded", "permission_denied"}
        st.write("API error code:", code if isinstance(code, str) and code in known_codes else "Unavailable or unrecognized")
        st.write("API key configured:", "Yes" if instructor_key() else "No")


# =========================================================
# PROMPT ENGINEERING PAGE
# =========================================================

def prompt_engineering_assignment_page():

    st.title(
        "Prompt Engineering Assignment: Warranty Analysis"
    )

    st.write(
        "Use generative AI to evaluate whether a customer's issue "
        "may qualify under a warranty."
    )

    api_key = instructor_key()

    student_name = st.text_input(
        "Enter your name:",
        key="warranty_student_name"
    )

    st.subheader(
        "Upload the Warranty Document"
    )

    uploaded_file = st.file_uploader(
        "Upload a PDF file",
        type=["pdf"],
        key="warranty_upload"
    )

    truncated_text = ""

    if uploaded_file:

        extracted_text = extract_text_from_pdf(
            uploaded_file
        )

        truncated_text = truncate_text(
            extracted_text
        )

        st.subheader(
            "Extracted Warranty Text"
        )

        st.text_area(
            "Text from the document:",
            truncated_text,
            height=200
        )

    st.subheader(
        "Write an Effective Prompt"
    )

    prompt = st.text_area(
        "Describe the customer's issue:",
        key="warranty_prompt"
    )

    if st.button(
        "Generate AI Response",
        key="warranty_generate"
    ):

        if (
            api_key
            and student_name
            and prompt
            and uploaded_file
        ):

            full_prompt = f"""
You are a warranty specialist assisting a customer.

Below is the warranty document:

{truncated_text}

The customer has the following issue:

{prompt}

Based only on the warranty information provided above,
determine whether this issue appears to qualify for a claim.

Explain your reasoning clearly.
"""

            try:

                response = fetch_ai_response(
                    api_key=api_key,
                    prompt=full_prompt,
                    model="gpt-6-luna",
                    max_tokens=1000
                )

                st.subheader(
                    "AI Warranty Evaluation"
                )


                save_interaction(
                    student_name,
                    prompt,
                    response
                )

                st.success(
                    "Your interaction has been saved."
                )

            except Exception as e:

                display_api_error(e)

        else:

            st.error(
                "Please provide your name, "
                "warranty document, and prompt."
            )

    if any(r["Module"] == st.session_state.nav for r in st.session_state.interactions):
        st.markdown("**Latest AI response**")
        st.markdown([r for r in st.session_state.interactions if r["Module"] == st.session_state.nav][-1]["AI Response"])

        st.download_button(
            label="Download Interactions as Excel",
            data=generate_excel(),
            file_name=(
                f"{student_name}_interactions.xlsx"
                if student_name
                else "interactions.xlsx"
            ),
            mime=(
                "application/"
                "vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            )
        )


# =========================================================
# ETHICS PAGE
# =========================================================

def ethics_in_ai_page():

    st.title("Ethics in AI")

    st.write(
        "This page covers ethical considerations "
        "when building and using AI systems."
    )

    st.subheader(
        "Watch the Ethics in AI Video"
    )

    st.video(
        "https://youtu.be/muLPOvIEtaw?"
        "si=VkX-Vma888dwDkDA"
    )

    st.subheader(
        "Key Ethical Topics"
    )

    st.markdown(
        """
- **Bias in AI:** How algorithms can perpetuate societal biases.
- **Transparency:** Understanding and communicating how AI systems make decisions.
- **Privacy:** Protecting users and sensitive information.
- **Accountability:** Determining responsibility for AI-assisted decisions.
"""
    )


# =========================================================
# SELF-SUPERVISED LEARNING PAGE
# =========================================================

def self_supervised_learning_page():
    student_name = st.text_input("Your full name", key="ssl_student")

    st.title(
        "Introduction to Self-Supervised Learning"
    )

    st.write(
        """
Self-supervised learning allows models to learn useful
representations from data without manually supplied labels.

In this exercise, you will mask part of an image and use
a classical OpenCV reconstruction technique (not a trained self-supervised model) to regenerate the
missing area.
"""
    )

    st.subheader(
        "Step 1: Upload an Image"
    )

    uploaded_file = st.file_uploader(
        "Upload an Image",
        type=["jpg", "png", "jpeg"],
        key="ssl_image"
    )

    if uploaded_file is not None:

        original_image = Image.open(
            uploaded_file
        ).convert("RGB")

        st.image(
            original_image,
            caption="Original Image",
            width="stretch"
        )

        st.subheader(
            "Step 2: Adjust Mask Size"
        )

        mask_size = st.slider(
            "Select Mask Size "
            "(percentage of image):",
            10,
            50,
            30
        )

        def mask_image(
            image,
            mask_percentage
        ):

            image_array = np.array(image)

            height, width, _ = (
                image_array.shape
            )

            mask = np.zeros(
                (height, width),
                dtype=np.uint8
            )

            mask_height = int(
                (mask_percentage / 100)**0.5
                * height
            )

            mask_width = int(
                (mask_percentage / 100)**0.5
                * width
            )

            rng = random.Random(42)
            start_x = rng.randint(
                0,
                width - mask_width
            )

            start_y = rng.randint(
                0,
                height - mask_height
            )

            mask[
                start_y:start_y + mask_height,
                start_x:start_x + mask_width
            ] = 255

            masked_image = (
                image_array.copy()
            )

            masked_image[
                start_y:start_y + mask_height,
                start_x:start_x + mask_width,
                :
            ] = 0

            return (
                Image.fromarray(masked_image),
                mask
            )

        masked_image, mask = mask_image(
            original_image,
            mask_size
        )

        st.image(
            masked_image,
            caption=(
                f"Masked Image "
                f"({mask_size}% masked)"
            ),
            width="stretch"
        )

        st.subheader(
            "Step 3: Regenerate the Masked Area"
        )

        if st.button(
            "Regenerate Masked Area"
        ):

            try:

                import cv2

                original_np = np.array(
                    masked_image
                )

                inpainted_image = cv2.inpaint(
                    original_np,
                    mask,
                    inpaintRadius=3,
                    flags=cv2.INPAINT_TELEA
                )

                if student_name.strip():
                    save_interaction(student_name.strip(), f"Image: {uploaded_file.name}; mask: {mask_size}%", "Classical OpenCV reconstruction completed. Screenshot recommended for visual evidence.")
                st.image(
                    Image.fromarray(
                        inpainted_image
                    ),
                    caption="Regenerated Image",
                    width="stretch"
                )

            except Exception as e:

                st.error(
                    "There was an error "
                    "regenerating the image."
                )

                st.code(str(e))

        st.subheader(
            "Reflection Questions"
        )

        st.markdown(
            """
1. How does the regenerated image compare with the original?
2. How does mask size affect reconstruction quality?
3. What limitations do you observe in this reconstruction method?
"""
        )


# =========================================================
# SUPERVISED / UNSUPERVISED PAGE
# =========================================================

def supervised_unsupervised_page():
    student_name = st.text_input("Your full name", key="ml_student")

    st.title(
        "Supervised and Unsupervised Learning"
    )

    st.write(
        """
This page introduces supervised and unsupervised
machine learning using simple business examples.
"""
    )

    st.header(
        "Supervised Learning"
    )

    st.write(
        "Supervised learning predicts outcomes "
        "using labeled examples."
    )

    st.subheader(
        "Example: Predicting Loan Approval"
    )

    income = st.slider(
        "Income ($):",
        2000,
        20000,
        8000,
        100
    )

    credit_score = st.slider(
        "Credit Score:",
        300,
        850,
        650,
        10
    )

    rng = np.random.default_rng(42)
    X = np.column_stack([rng.integers(2000, 20001, 500), rng.integers(300, 851, 500)])
    y = ((X[:, 0] > 5000) & (X[:, 1] > 600)).astype(int)
    clf = DecisionTreeClassifier(max_depth=3, random_state=42).fit(X, y)
    approval = "Approved" if clf.predict([[income, credit_score]])[0] else "Rejected"
    st.caption("Toy classifier trained on synthetic labels derived from a rule; not suitable for real lending decisions.")

    st.write(
        f"Loan Status: **{approval}**"
    )

    st.header(
        "Unsupervised Learning"
    )

    st.write(
        "Unsupervised learning identifies "
        "patterns in unlabeled data."
    )

    st.subheader(
        "Example: Product Clustering"
    )

    if "product_data" not in st.session_state:

        st.session_state.product_data = (
            pd.DataFrame(
                {
                    "Price": np.concatenate(
                        [
                            np.random.randint(
                                10,
                                100,
                                30
                            ),
                            np.random.randint(
                                100,
                                300,
                                40
                            ),
                            np.random.randint(
                                300,
                                500,
                                30
                            )
                        ]
                    ),

                    "Rating": np.concatenate(
                        [
                            np.random.uniform(
                                1,
                                2.5,
                                30
                            ),
                            np.random.uniform(
                                2.5,
                                4,
                                40
                            ),
                            np.random.uniform(
                                4,
                                5,
                                30
                            )
                        ]
                    ).round(1),

                    "Cluster": np.concatenate(
                        [
                            np.full(30, 1),
                            np.full(40, 2),
                            np.full(30, 3)
                        ]
                    )
                }
            )
        )

    product_data = (
        st.session_state.product_data
    )

    from sklearn.preprocessing import StandardScaler
    product_data = product_data.copy()
    product_data["Cluster"] = KMeans(n_clusters=3, random_state=42, n_init=10).fit_predict(StandardScaler().fit_transform(product_data[["Price", "Rating"]])) + 1
    selected_cluster = st.selectbox(
        "Select a Cluster to Highlight:",
        product_data[
            "Cluster"
        ].unique()
    )

    fig, ax = plt.subplots(
        figsize=(8, 6)
    )

    for cluster in product_data[
        "Cluster"
    ].unique():

        cluster_points = (
            product_data[
                product_data[
                    "Cluster"
                ] == cluster
            ]
        )

        alpha = (
            1.0
            if cluster == selected_cluster
            else 0.3
        )

        ax.scatter(
            cluster_points["Price"],
            cluster_points["Rating"],
            label=f"Cluster {cluster}",
            alpha=alpha
        )

    ax.set_xlabel("Price ($)")
    ax.set_ylabel("Rating (1-5)")
    ax.legend()

    st.pyplot(fig)

    plt.close(fig)

    st.header(
        "Reflection Questions"
    )

    st.markdown(
        """
1. What factors might influence the loan approval decision?
2. What insights can you gain from the product clusters?
"""
    )

    reflection = st.text_area("Your Reflections:")
    if st.button("Record this experiment", key="ml_record"):
        if student_name.strip():
            save_interaction(student_name.strip(), f"Income: {income}; credit score: {credit_score}; selected cluster: {selected_cluster}", f"Loan status: {approval}; cluster size: {int((product_data['Cluster'] == selected_cluster).sum())}\nReflection: {reflection}")
        else:
            st.warning("Enter your full name first.")


# =========================================================
# FINE-TUNING PAGE
# =========================================================

def fine_tuning_page():

    st.title("LLM Customization: Fine-Tuning Simulation")

    st.info(
        "This activity simulates the idea of adapting "
        "a language model using examples. It does not "
        "perform actual model fine-tuning."
    )

    st.subheader(
        "Scenario: Restaurant Review Chatbot"
    )

    st.write(
        """
Imagine that you are customizing an AI assistant
to respond to restaurant reviews.

Select examples and observe how the examples influence
the model's response.
"""
    )

    examples = [

        {
            "review":
                "The pasta was amazing!",

            "response":
                "Thank you! We're thrilled "
                "you enjoyed it."
        },

        {
            "review":
                "The service was slow.",

            "response":
                "We apologize for the delay "
                "and will work to improve."
        },

        {
            "review":
                "Do you have vegan options?",

            "response":
                "Yes, we offer several vegan "
                "dishes. Let me assist you!"
        },

        {
            "review":
                "The ambiance was perfect.",

            "response":
                "Thank you! We're glad you "
                "liked the atmosphere."
        },

        {
            "review":
                "The food was overpriced.",

            "response":
                "We appreciate your feedback "
                "and will review our pricing."
        },

        {
            "review":
                "Can you recommend a "
                "gluten-free dessert?",

            "response":
                "Certainly! We have a delicious "
                "gluten-free chocolate cake."
        },

        {
            "review":
                "The delivery was late.",

            "response":
                "We sincerely apologize for "
                "the delay."
        },

        {
            "review":
                "The waiter was very rude.",

            "response":
                "We are sorry to hear about "
                "your experience."
        },

        {
            "review":
                "I loved the ambiance, "
                "but the food was cold.",

            "response":
                "Thank you for the feedback. "
                "We will work on serving "
                "food at the proper temperature."
        },

        {
            "review":
                "The vegetarian options "
                "are limited.",

            "response":
                "We appreciate your input "
                "and will consider expanding "
                "our vegetarian options."
        }
    ]

    st.subheader(
        "Step 1: Select Training Examples"
    )

    selected_examples = []

    for i, example in enumerate(
        examples
    ):

        if st.checkbox(
            (
                f"Include Example {i + 1}: "
                f"'{example['review']}'"
            ),
            value=True,
            key=f"example_{i}"
        ):

            selected_examples.append(
                example
            )

    st.subheader(
        "Step 2: Adjust Generation Settings"
    )

    temperature = st.slider(
        "Temperature",
        min_value=0.0,
        max_value=1.0,
        value=0.5,
        step=0.1,
        key="finetune_temperature",
        help=(
            "Lower values make responses more focused and consistent; "
            "higher values allow more variation."
        )
    )

    max_tokens = st.slider(
        "Maximum Response Length (tokens)",
        min_value=50,
        max_value=100,
        value=50,
        step=10,
        key="finetune_max_tokens"
    )

    st.caption(
        "For the assignment, compare Temperature 0.5 / 50 tokens "
        "with Temperature 1.0 / 100 tokens."
    )

    st.subheader(
        "Step 3: Test the Chatbot"
    )

    api_key = instructor_key()

    student_name = st.text_input(
        "Enter your name:",
        key="finetune_student"
    )

    test_review = st.text_input(
        "Enter a sample review:",
        key="finetune_review"
    )

    if st.button(
        "Generate Response",
        key="finetune_generate"
    ):

        if (
            selected_examples
            and test_review
            and api_key
            and student_name
        ):

            prompt = (
                "You are a restaurant customer-service "
                "assistant.\n\n"
                "Use the following examples as guidance "
                "for your response style:\n\n"
            )

            for example in (
                selected_examples
            ):

                prompt += (
                    f"Review: "
                    f"{example['review']}\n"
                    f"Response: "
                    f"{example['response']}\n\n"
                )

            prompt += (
                "Now respond to the following "
                "customer review:\n\n"
                f"Review: {test_review}\n"
                "Response:"
            )

            try:

                response = fetch_ai_response(
                    api_key=api_key,
                    prompt=prompt,
                    model="gpt-6-luna",
                    max_tokens=max_tokens,
                    temperature=temperature
                )

                st.success(
                    "Chatbot Response"
                )


                save_interaction(
                    student_name,
                    f"Temperature: {temperature}; max tokens: {max_tokens}\n{prompt}",
                    response
                )

            except Exception as e:

                display_api_error(e)

        else:

            st.error(
                "Please select examples, "
                "enter a review, provide your "
                "and enter your name."
            )

    if any(r["Module"] == st.session_state.nav for r in st.session_state.interactions):
        st.markdown("**Latest AI response**")
        st.markdown([r for r in st.session_state.interactions if r["Module"] == st.session_state.nav][-1]["AI Response"])

        st.subheader(
            "Step 4: Download Your Interactions"
        )

        st.download_button(
            label="Download Interactions",
            data=generate_excel(),
            file_name=(
                f"{student_name}_interactions.xlsx"
                if student_name
                else "interactions.xlsx"
            ),
            mime=(
                "application/"
                "vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            )
        )

    st.subheader(
        "Reflection Questions"
    )

    st.markdown(
        """
1. How did the selected examples influence the chatbot's response?
2. What happened when you added or removed different types of examples?
3. What are the limitations of using only a small number of examples?
4. How is this simulation different from actual model fine-tuning?
"""
    )


# =========================================================
# CUSTOM GPT PAGE
# =========================================================

def custom_gpt_page():

    st.title(
        "Build Your Own AI Assistant"
    )

    student_name = st.text_input("Your full name", key="custom_student")
    gpt_name = st.text_input(
        "Give your GPT a name:",
        "CyberTutor"
    )

    api_key = instructor_key()

    persona = st.text_area(
        "Persona Instructions",
        (
            "You are an AI tutor "
            "specializing in cybersecurity."
        )
    )

    model = st.radio(
        "Choose Model:",
        [
            "gpt-6-luna",
            "gpt-6.1-terra"
        ],
        index=0
    )

    max_tokens = st.slider(
        "Max Output Tokens",
        100,
        2000,
        500
    )

    uploaded_file = (
        st.file_uploader(
            "Upload a Knowledge Base (TXT)",
            type=["txt"],
            key="custom_kb"
        )
    )

    kb_content = ""

    if uploaded_file is not None:

        kb_content = (
            uploaded_file
            .read()
            .decode(
                "utf-8",
                errors="ignore"
            )
        )

    kb_content = kb_content[:8000]
    system_prompt = (
        persona
        + "\n\n"
        + (
            "Use the following knowledge base "
            "when relevant:\n"
            + kb_content
            if kb_content
            else ""
        )
    )

    st.subheader(
        f"You are chatting with {gpt_name}"
    )

    if (
        "custom_messages"
        not in st.session_state
    ):

        st.session_state.custom_messages = []

    for msg in (
        st.session_state.custom_messages
    ):

        st.chat_message(
            msg["role"]
        ).write(
            msg["content"]
        )

    user_input = st.text_area(
        "Ask me anything:",
        key="custom_user_input",
        placeholder="Type your message here..."
    )

    col1, col2 = st.columns(
        [1, 1]
    )

    with col1:

        send_button = st.button(
            "Send",
            key="custom_send"
        )

    with col2:

        clear_button = st.button(
            "Clear Conversation",
            key="custom_clear"
        )

    if clear_button:

        st.session_state.custom_messages = []

        st.rerun()

    if send_button:

        if not api_key:

            st.error(
                "Instructor API access is not configured."
            )

        elif not student_name.strip():
            st.error("Enter your full name before sending.")
        elif not user_input.strip():

            st.error(
                "Please enter a message."
            )

        else:

            st.session_state.custom_messages.append(
                {
                    "role": "user",
                    "content": user_input
                }
            )

            try:

                response = fetch_ai_response(
                    api_key=api_key,
                    prompt="\n".join(f"{m['role']}: {m['content']}" for m in st.session_state.custom_messages[-7:]),
                    model=model,
                    max_tokens=max_tokens,
                    system_prompt=system_prompt
                )

                st.session_state.custom_messages.append(
                    {
                        "role": "assistant",
                        "content": response
                    }
                )

                save_interaction(student_name.strip(), f"Assistant: {gpt_name}\nModel: {model}\nPersona: {persona}\nPrompt: {user_input}", response)
                st.rerun()

            except Exception as e:
                st.session_state.custom_messages.pop()
                display_api_error(e)


# =========================================================
# NAVIGATION
# =========================================================

def welcome_page():
    st.title("Welcome to ISM 312 — AI Readiness Check")
    st.info("Required activity · Submit evidence in Canvas · No personal API key required")
    st.write("Complete one AI interaction, then submit an Excel report or screenshot to Canvas.")
    with st.form("welcome_form"):
        name = st.text_input("Step 1 · Your full name", max_chars=120)
        prompt = st.text_area("Step 2 · Ask AI a question about business or learning", value="How can generative AI help businesses make better decisions?", max_chars=1000)
        submit = st.form_submit_button("Generate AI response", type="primary")
    if submit:
        if not name.strip() or not prompt.strip():
            st.warning("Enter your name and a question.")
        else:
            try:
                response = fetch_ai_response(instructor_key(), prompt, max_tokens=350, system_prompt="You are a friendly introductory AI learning assistant. Answer concisely and explain one limitation where relevant.")
                save_interaction(name.strip(), prompt.strip(), response)
            except Exception as e:
                display_api_error(e)
    records = [r for r in st.session_state.interactions if r['Module'] == st.session_state.nav]
    if records:
        r = records[-1]
        with st.container(border=True):
            st.success("Successful AI interaction — ready to submit")
            st.write("Student:", r['Student Name'])
            st.write("Timestamp:", r['Timestamp'])
            st.write("Your prompt:", r['Prompt'])
            st.markdown("**AI response**")
            st.markdown(r['AI Response'])
        st.subheader("Step 3 · Submit your evidence")
        st.write("Download the Excel report OR take a screenshot of the successful interaction above. Upload either to the Welcome assignment in Canvas.")
        st.download_button("Download Excel interaction report", generate_excel(), "welcome_interactions.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def token_playground():
    st.title("How LLMs Work — Tokenization Playground")
    st.write("Models process text as tokens, not necessarily whole words. Explore a simplified illustration of text segmentation.")
    import re
    sample = st.text_area("Try a sentence, punctuation, or another language", "Generative AI is transforming business!", max_chars=2000)
    pieces = re.findall(r"\w+|[^\w\s]|\s+", sample)
    st.metric("Illustrative segments (not actual model tokens)", len(pieces))
    st.code(" | ".join(repr(p) for p in pieces), language=None)
    st.caption("Real tokenizers use learned vocabularies and may split words differently. This demonstration makes no API calls.")
    st.write("Try a long technical word, then a sentence with emojis. What changes?")


def strategic_playground():
    st.title("Strategic AI Use — Assess, Plan, Learn")
    task = st.selectbox("Choose a task", ["Prepare for an exam", "Analyze a business case", "Draft a presentation"])
    assess = st.text_area("Assess: What do you already know and what is missing?", key="apl_a")
    plan = st.text_area("Plan: What should AI help with, and what will you do yourself?", key="apl_p")
    learn = st.text_area("Learn: How will you verify the result and demonstrate your understanding?", key="apl_l")
    if st.button("Review my plan"):
        if all(x.strip() for x in (assess,plan,learn)):
            st.success("All three stages addressed. Check your plan against course AI-use policies.")
            st.write(task, assess, plan, learn)
        else: st.warning("Complete all three stages first.")


def scenario_lab(title, scenario, options, feedback):
    st.title(title)
    st.write(scenario)
    choice = st.radio("What would you do?", options, index=None)
    if st.button("Explore the consequences"):
        if choice is None: st.warning("Select an option first.")
        else: st.info(feedback[options.index(choice)])


def ethics_lab():
    ethics_in_ai_page()
    scenario_lab("Academic integrity challenge", "A classmate asks AI to write an entire graded reflection.", ["Submit unchanged", "Use AI for brainstorming if permitted, then write independently", "Assume all AI use is prohibited"], ["This may violate course rules and misrepresent learning.", "Check the assignment policy, verify claims and disclose assistance as required.", "Policies vary by assignment; check the actual rules."])


def ceo_lab():
    st.title("AI-Powered CEO Simulator")
    st.write("Allocate a fictional $100,000 AI investment across business priorities.")
    a=st.slider("Customer service (%)",0,100,40)
    b=st.slider("Operations (%)",0,100,30)
    c=st.slider("Employee training and governance (%)",0,100,30)
    st.metric("Allocated budget", f"${(a+b+c)*1000:,}")
    if a+b+c != 100: st.warning("Adjust allocations to total 100%.")
    else:
        st.success("Budget balanced.")
        st.bar_chart(pd.DataFrame({"Investment ($)": [a*1000,b*1000,c*1000]},index=["Customer service","Operations","Training and governance"]))
        st.write("Which benefits would you measure? What risks remain? This is a planning exercise, not a forecast.")


def responsible_lab():
    scenario_lab("Responsible AI Decision Lab", "A hiring model has lower accuracy for one applicant group. Management wants to deploy it immediately.", ["Deploy unchanged", "Pause and investigate disparities", "Remove group labels and assume fairness"], ["Known disparities may harm applicants; investigate before deployment.", "Evaluate data, error rates, job relevance and human oversight before deciding.", "Removing labels does not eliminate proxy variables or disparities."])


def governance_lab():
    scenario_lab("AI Business Strategy and Governance", "A vendor offers an AI assistant that processes customer records. What is your first step?", ["Upload real records immediately", "Pilot with synthetic data and review vendor controls", "Approve based on the vendor demo alone"], ["This risks unauthorized disclosure.", "A controlled pilot and privacy, security and contractual review reduce risk.", "A demo does not establish suitability, security or compliance."])


def submission_evidence():
    st.divider()
    st.subheader("Submit your evidence to Canvas")
    st.write("Submit an Excel interaction report OR a screenshot showing your name, activity inputs and results. Follow the assignment instructions in Canvas. Download before closing or refreshing this session.")
    records = [r for r in st.session_state.interactions if r["Module"] == st.session_state.nav]
    if records:
        with st.container(border=True):
            st.write("Student:", records[-1]["Student Name"])
            st.write("Latest recorded input:", records[-1]["Prompt"])
            st.write("Latest recorded result:", records[-1]["AI Response"])
        st.download_button("Download Excel evidence for Canvas", generate_excel(), "interaction_evidence.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="canvas_evidence_download", on_click="ignore")
    else:
        st.caption("Complete an interaction to enable the Excel report. For visual experiments, capture the results on screen.")


MODULES = [
    ("Welcome", "AI Readiness Check", "Test access and submit your first AI interaction.", True, welcome_page),
    ("Week 1", "Self-Supervised Learning", "Explore masking and reconstruction.", True, self_supervised_learning_page),
    ("Week 2", "How LLMs Work", "Explore text segmentation.", False, token_playground),
    ("Week 3", "Strategic AI Use", "Practice Assess–Plan–Learn.", False, strategic_playground),
    ("Week 4", "Supervised and Unsupervised Learning", "Experiment with classification and clustering.", True, supervised_unsupervised_page),
    ("Week 5", "LLM Fine-Tuning Simulation", "Explore few-shot examples and generation settings.", True, fine_tuning_page),
    ("Weeks 6 & 7", "Prompt Engineering: Warranty Analysis", "Analyze warranty claims with AI.", True, prompt_engineering_assignment_page),
    ("Weeks 8 & 9", "Custom GPT Assistant", "Build and test your own AI assistant.", True, custom_gpt_page),
    ("Weeks 10 & 11", "Ethics and Responsible Use", "Explore academic integrity and ethical AI.", False, ethics_lab),
    ("Week 12", "AI-Powered CEO Simulator", "Allocate a fictional AI investment.", False, ceo_lab),
    ("Week 13", "Responsible AI Decision Lab", "Explore fairness and oversight.", False, responsible_lab),
    ("Week 14", "AI Business Strategy and Governance", "Evaluate a business AI adoption scenario.", False, governance_lab),
]
labels = ["Home"] + [f"{m[0]} · {m[1]}" for m in MODULES]
def go(label):
    st.session_state.nav = label
if st.session_state.get("nav") not in labels:
    st.session_state.nav = "Home"
st.sidebar.title("ISM 312 · Learning Lab")
st.sidebar.caption("Select your Canvas week · * Canvas submission required")
st.sidebar.radio("Modules", labels, key="nav", label_visibility="collapsed", format_func=lambda x: x + (" *" if x != "Home" and MODULES[labels.index(x)-1][3] else ""))
st.sidebar.divider()
st.sidebar.caption(f"AI requests this session: {st.session_state.get('api_calls',0)} / 40")
page = st.session_state.nav
if page == "Home":
    st.markdown("<div style='background:#10243e;color:white;padding:2rem;border-radius:16px'><small style='color:#e8c77a'>UNCG · BRYAN SCHOOL · ISM 312</small><h1 style='color:white'>Generative AI Learning Lab</h1><p>Explore. Experiment. Build.</p></div>", unsafe_allow_html=True)
    st.subheader("Start here")
    st.write("New to the lab? Complete the Welcome activity first. Then select the week listed in Canvas.")
    st.button("Start Welcome activity →", on_click=go, args=(labels[1],), type="primary")
    st.info("All required activities are submitted and graded in Canvas. Download your interaction report or capture a screenshot before leaving the lab.")
    st.subheader("Your semester roadmap")
    for start in range(0,len(MODULES),2):
        for col, idx in zip(st.columns(2),range(start,min(start+2,len(MODULES)))):
            with col:
                with st.container(border=True):
                    m=MODULES[idx]
                    st.caption(m[0] + (" · CANVAS SUBMISSION REQUIRED" if m[3] else " · OPTIONAL EXPLORATION"))
                    st.subheader(m[1])
                    st.write(m[2])
                    st.button("Open module →", key=f"open{idx}", on_click=go,args=(labels[idx+1],),width="stretch",type="primary" if m[3] else "secondary")
else:
    idx=labels.index(page)
    m=MODULES[idx-1]
    st.caption(f"ISM 312 / {m[0]} / " + ("CANVAS SUBMISSION REQUIRED" if m[3] else "OPTIONAL EXPLORATION"))
    top=st.columns(3)
    top[0].button("← Previous",key="top_prev",on_click=go,args=(labels[idx-1],),width="stretch")
    top[1].button("Home",key="top_home",on_click=go,args=("Home",),width="stretch")
    top[2].button("Next →",key="top_next",on_click=go,args=(labels[min(idx+1,len(MODULES))],),disabled=idx==len(MODULES),width="stretch")
    if m[3]:
        st.info("Required activity: submit your interaction evidence (Excel report or screenshot) to the corresponding Canvas assignment. Nothing is graded or submitted here.")
    else:
        st.caption("Optional exploration — no Canvas submission required.")
    m[4]()
    if m[3]:
        submission_evidence()
    st.divider()
    cols=st.columns(3)
    cols[0].button("← Previous",key="bottom_prev",on_click=go,args=(labels[idx-1],),width="stretch")
    cols[1].button("Home",key="bottom_home",on_click=go,args=("Home",),width="stretch")
    cols[2].button("Next →",key="bottom_next",on_click=go,args=(labels[min(idx+1,len(MODULES))],),disabled=idx==len(MODULES),width="stretch")

with st.sidebar.expander("Session token usage"):
    usage = st.session_state.get("usage", [])
    if usage:
        st.dataframe(pd.DataFrame(usage))
        st.caption(f"Estimated cost: ${sum(r['Estimated USD'] for r in usage):.4f}")
    else:
        st.caption("No recorded API usage yet.")
