from openai import OpenAI
import streamlit as st
import pandas as pd
import datetime
from io import BytesIO
import numpy as np
from PIL import Image
import random
import matplotlib.pyplot as plt
import PyPDF2


# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="AI Education App",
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
# SIDEBAR THEME
# =========================================================

st.sidebar.title("Accessibility Mode")

theme = st.sidebar.radio(
    "Select Theme:",
    ["Light", "Dark"],
    key="theme_radio"
)

if theme != st.session_state.theme:
    st.session_state.theme = theme


# =========================================================
# THEME COLORS
# =========================================================

if st.session_state.theme == "Light":
    page_bg_color = "#FFFFFF"
    font_color = "#000000"
    sidebar_bg_color = "#F0F0F0"
    button_bg_color = "#4CAF50"
    button_hover_color = "#3E8E41"
    input_bg_color = "#FFFFFF"
    input_focus_color = "#4CAF50"
    dropdown_bg_color = "#FFFFFF"
    dropdown_text_color = "#000000"
    dropdown_hover_bg_color = "#E0E0E0"

else:
    page_bg_color = "#2E2E2E"
    font_color = "#FFFFFF"
    sidebar_bg_color = "#1E1E1E"
    button_bg_color = "#007BFF"
    button_hover_color = "#0056B3"
    input_bg_color = "#3E3E3E"
    input_focus_color = "#007BFF"
    dropdown_bg_color = "#444444"
    dropdown_text_color = "#FFFFFF"
    dropdown_hover_bg_color = "#555555"


# =========================================================
# CUSTOM CSS
# =========================================================

page_style = f"""
<style>

.stApp {{
    background-color: {page_bg_color};
}}

h1, h2, h3, h4, h5, p, div {{
    font-family: Arial, sans-serif;
    color: {font_color};
}}

section[data-testid="stSidebar"] {{
    background-color: {sidebar_bg_color};
}}

section[data-testid="stSidebar"] * {{
    color: {font_color} !important;
}}

input, textarea {{
    background-color: {input_bg_color};
    color: {font_color};
    border: 1px solid #555555;
    border-radius: 5px;
    padding: 5px;
}}

input:focus, textarea:focus {{
    border: 1px solid {input_focus_color};
    outline: none;
}}

button {{
    background-color: {button_bg_color} !important;
    color: white !important;
    border: none;
    border-radius: 5px;
    padding: 10px;
    font-weight: bold;
}}

button:hover {{
    background-color: {button_hover_color} !important;
}}

div[data-baseweb="select"] > div {{
    background-color: {dropdown_bg_color};
    color: {dropdown_text_color};
    border-radius: 5px;
    border: 1px solid {input_focus_color};
}}

div[role="listbox"] {{
    background-color: {dropdown_bg_color};
}}

div[role="listbox"] ul li {{
    color: {dropdown_text_color};
}}

</style>
"""

st.markdown(page_style, unsafe_allow_html=True)


# =========================================================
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
            "Prompt": prompt,
            "AI Response": response
        }
    )


def generate_excel():

    df = pd.DataFrame(st.session_state.interactions)

    output = BytesIO()

    with pd.ExcelWriter(
        output,
        engine="xlsxwriter"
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
    model="gpt-5.6-luna",
    max_tokens=1000,
    system_prompt=None,
    temperature=None
):

    if not api_key:
        raise ValueError("No OpenAI API key was provided.")

    client = OpenAI(api_key=api_key)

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
        "max_output_tokens": max_tokens
    }

    # Temperature is optional so other pages keep their existing behavior.
    # The Fine-Tuning activity supplies it explicitly for the classroom experiment.
    if temperature is not None:
        request_args["temperature"] = temperature

    response = client.responses.create(**request_args)

    if not response.output_text:
        raise ValueError(
            "The model returned an empty response."
        )

    return response.output_text.strip()


# =========================================================
# FRIENDLY API ERROR HANDLER
# =========================================================

def display_api_error(error):

    error_text = str(error).lower()

    if "api key" in error_text or "authentication" in error_text:

        st.error(
            "The OpenAI API key appears to be invalid. "
            "Please verify your API key and try again."
        )

    elif "quota" in error_text or "billing" in error_text:

        st.error(
            "The OpenAI API account does not appear to have "
            "available API credits. Please check billing and usage "
            "for your OpenAI API account."
        )

    elif "rate limit" in error_text:

        st.error(
            "The OpenAI API rate limit was reached. "
            "Please wait briefly and try again."
        )

    elif "model" in error_text:

        st.error(
            "The selected OpenAI model is unavailable for this "
            "API account. Please select another model."
        )

    else:

        st.error(
            "The OpenAI request could not be completed. "
            "Please verify your API key, billing status, "
            "and Internet connection."
        )

        with st.expander("Technical error details"):
            st.code(str(error))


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

    api_key = st.text_input(
        "Enter your OpenAI API Key:",
        type="password",
        key="warranty_api_key"
    )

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
                    model="gpt-5.6-luna",
                    max_tokens=1000
                )

                st.subheader(
                    "AI Warranty Evaluation"
                )

                st.markdown(response)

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
                "Please provide your name, API key, "
                "warranty document, and prompt."
            )

    if st.session_state.interactions:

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

    st.title(
        "Introduction to Self-Supervised Learning"
    )

    st.write(
        """
Self-supervised learning allows models to learn useful
representations from data without manually supplied labels.

In this exercise, you will mask part of an image and use
an image reconstruction technique to regenerate the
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
            use_container_width=True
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
                (mask_percentage / 100)
                * height
            )

            mask_width = int(
                (mask_percentage / 100)
                * width
            )

            start_x = random.randint(
                0,
                width - mask_width
            )

            start_y = random.randint(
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
            use_container_width=True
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
                    original_image
                )

                inpainted_image = cv2.inpaint(
                    original_np,
                    mask,
                    inpaintRadius=3,
                    flags=cv2.INPAINT_TELEA
                )

                st.image(
                    Image.fromarray(
                        inpainted_image
                    ),
                    caption="Regenerated Image",
                    use_container_width=True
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

    approval = (
        "Approved"
        if (
            income > 5000
            and credit_score > 600
        )
        else "Rejected"
    )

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

    st.text_area(
        "Your Reflections:"
    )


# =========================================================
# FINE-TUNING PAGE
# =========================================================

def fine_tuning_page():

    st.title(
        "Fine-Tuning LLM Models"
    )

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

    api_key = st.text_input(
        "Enter your OpenAI API Key:",
        type="password",
        key="finetune_api_key"
    )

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
                    model="gpt-5.6-luna",
                    max_tokens=max_tokens,
                    temperature=temperature
                )

                st.success(
                    "Chatbot Response"
                )

                st.markdown(
                    response
                )

                save_interaction(
                    student_name,
                    test_review,
                    response
                )

            except Exception as e:

                display_api_error(e)

        else:

            st.error(
                "Please select examples, "
                "enter a review, provide your "
                "API key, and enter your name."
            )

    if st.session_state.interactions:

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

    gpt_name = st.sidebar.text_input(
        "Give your GPT a name:",
        "CyberTutor"
    )

    api_key = st.sidebar.text_input(
        "Enter OpenAI API Key:",
        type="password",
        key="custom_gpt_api_key"
    )

    persona = st.sidebar.text_area(
        "Persona Instructions",
        (
            "You are an AI tutor "
            "specializing in cybersecurity."
        )
    )

    model = st.sidebar.radio(
        "Choose Model:",
        [
            "gpt-5.6-luna",
            "gpt-5.6-terra"
        ],
        index=0
    )

    max_tokens = st.sidebar.slider(
        "Max Output Tokens",
        100,
        2000,
        500
    )

    uploaded_file = (
        st.sidebar.file_uploader(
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
                "Please enter your OpenAI API key."
            )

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
                    prompt=user_input,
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

                st.rerun()

            except Exception as e:

                display_api_error(e)


# =========================================================
# NAVIGATION
# =========================================================

page = st.sidebar.selectbox(
    "Select a Page",
    [
        "Prompt Engineering",
        "Ethics in AI",
        "Self-Supervised Learning",
        "Supervised and Unsupervised Learning",
        "Fine-Tuning LLM Models",
        "Custom GPT Assistant"
    ],
    key="page_selector"
)


# =========================================================
# PAGE ROUTING
# =========================================================

if page == "Prompt Engineering":

    prompt_engineering_assignment_page()

elif page == "Ethics in AI":

    ethics_in_ai_page()

elif page == "Self-Supervised Learning":

    self_supervised_learning_page()

elif page == (
    "Supervised and Unsupervised Learning"
):

    supervised_unsupervised_page()

elif page == (
    "Fine-Tuning LLM Models"
):

    fine_tuning_page()

elif page == (
    "Custom GPT Assistant"
):

    custom_gpt_page()
