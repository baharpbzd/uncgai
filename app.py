st.session_state.custom_messages = []

        st.rerun()

    if send_button:

        if not api_key:

            st.error(
                "Instructor API access is not configured."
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

                st.rerun()

            except Exception as e:
                st.session_state.custom_messages.pop()
                display_api_error(e)


# =========================================================
# NAVIGATION
# =========================================================

MODULES = [
    ("Prompt Engineering", "Analyze warranty claims with AI.", prompt_engineering_assignment_page),
    ("Ethics in AI", "Explore responsible AI principles.", ethics_in_ai_page),
    ("Self-Supervised Learning", "Explore masking and reconstruction.", self_supervised_learning_page),
    ("Supervised and Unsupervised Learning", "Experiment with classification and clustering.", supervised_unsupervised_page),
    ("Fine-Tuning LLM Models", "Explore few-shot examples and generation settings.", fine_tuning_page),
    ("Custom GPT Assistant", "Build and test your own AI assistant.", custom_gpt_page),
]
labels = ["Home"] + [f"{i:02d} · {m[0]}" for i,m in enumerate(MODULES,1)]
def go(label):
    st.session_state.nav = label
if "nav" not in st.session_state:
    st.session_state.nav = "Home"
st.sidebar.title("Learning Lab")
st.sidebar.caption("Select your assignment")
st.sidebar.radio("Modules", labels, key="nav", label_visibility="collapsed")
st.sidebar.divider()
st.sidebar.caption(f"AI requests this session: {st.session_state.get('api_calls',0)} / 40")
page = st.session_state.nav
if page == "Home":
    st.markdown("<div style='background:#10243e;color:white;padding:2rem;border-radius:16px'><small style='color:#e8c77a'>UNCG · BRYAN SCHOOL</small><h1 style='color:white'>Generative AI Learning Lab</h1><p>Explore. Experiment. Build.</p></div>", unsafe_allow_html=True)
    st.subheader("Choose your learning module")
    st.caption("Open the module listed in your Canvas assignment. No personal API key required.")
    for start in range(0,6,2):
        for col, idx in zip(st.columns(2),range(start,start+2)):
            with col:
                with st.container(border=True):
                    st.caption(f"MODULE {idx+1:02d}")
                    st.subheader(MODULES[idx][0])
                    st.write(MODULES[idx][1])
                    st.button("Open module →", key=f"open{idx}", on_click=go,args=(labels[idx+1],),width="stretch",type="primary")
else:
    idx = labels.index(page)
    st.caption(f"HOME / MODULE {idx:02d} OF 06")
    st.progress(idx/6, text="Module position (not completion)")
    MODULES[idx-1][2]()
    st.divider()
    cols = st.columns(3)
    cols[0].button("← Previous", on_click=go,args=(labels[idx-1],),width="stretch")
    cols[1].button("Home", on_click=go,args=("Home",),width="stretch")
    cols[2].button("Next →", on_click=go,args=(labels[min(idx+1,6)],),disabled=idx==6,width="stretch")
with st.sidebar.expander("Session token usage"):
    usage = st.session_state.get("usage", [])
    if usage:
        st.dataframe(pd.DataFrame(usage))
        st.caption(f"Estimated cost: ${sum(r['Estimated USD'] for r in usage):.4f}")
    else:
        st.caption("No recorded API usage yet.")
