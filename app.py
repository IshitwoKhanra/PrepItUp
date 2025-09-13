import os
import json
from langchain.prompts import ChatPromptTemplate
import streamlit as st
from langchain_groq import ChatGroq
import io
import markdown2
from xhtml2pdf import pisa
from dotenv import load_dotenv
load_dotenv()

st.sidebar.title("Settings")
api_key=st.sidebar.text_input("Enter your GroqAI API Key:",type="password")

if not api_key:
    st.error("Please set your GROQ_API_KEY as an environment variable.")
    st.stop()

llm=ChatGroq(model_name="gemma2-9b-it",temperature=0.3,groq_api_key=api_key)

st.title("PrepItUp")
st.write("An AI-Powered Question generator along with SOCA Analysis for JEE Students")


with st.form("mcq_form"):
    topic = st.text_input("Enter topics you want to practice (e.g.Electrostatics,Atomic Structure, Calculus):")
    num_qs = st.slider("Number of questions", 1, 20, 5)
    generate_btn = st.form_submit_button("Generate MCQs")

if generate_btn and topic:
    ques_prompt = ChatPromptTemplate.from_template(
        """Generate {num_qs} multiple choice questions based on the JEE Mains and Advanced Examination and from within the JEE Mains and Advanced syllabus on the topics "{topic}".
        Each question should be in JSON format:
        {{
        "question": "...",
        "options": ["A", "B", "C", "D"],
        "answer": "Correct option"
        }}
        Return only valid JSON list."""
    )

    ques_chain = ques_prompt | llm
    answers = ques_chain.invoke({"num_qs": num_qs, "topic": topic})

    try:
        questions = json.loads(answers.content)
        st.session_state["questions"] = questions
        st.success("MCQs generated!")
    except Exception as e:
        st.error(f"Could not parse MCQs: {e}")


if "questions" in st.session_state:
    with st.form("quiz_form"):

        if "user_answers" not in st.session_state:
            st.session_state["user_answers"] = {}

        for i, q in enumerate(st.session_state["questions"], 1):
            st.session_state["user_answers"][i] = st.radio(
                f"Q{i}. {q['question']}",
                q["options"],
                index=None,
                key=f"q{i}"
            )

        submit_quiz = st.form_submit_button("Submit Answers")
    if submit_quiz:
        score = 0
        test_results=[]
        for i, q in enumerate(st.session_state["questions"], 1):
            user_ans = st.session_state["user_answers"][i]
            correct_ans = q["answer"]

            if correct_ans in ["A", "B", "C", "D"]:
                idx = ["A", "B", "C", "D"].index(correct_ans)
                correct_ans = q["options"][idx]

            is_correct = (user_ans == correct_ans)
            if user_ans == correct_ans:
                score += 1
            
            test_results.append({
            "question": q["question"],
            "options": q["options"],
            "correct_answer": correct_ans,
            "user_answer": user_ans,
            "is_correct": is_correct
        })

        st.success(f"Your Score: {score}/{len(st.session_state['questions'])}")

        st.subheader("Question-wise Results")
        for i, result in enumerate(test_results, 1):
            if result["is_correct"]:
                st.markdown(f"✅ **Q{i}: {result['question']}**")
                st.markdown(f"- Your Answer: **{result['user_answer']}**")
            else:
                st.markdown(f"❌ **Q{i}: {result['question']}**")
                st.markdown(f"- Your Answer: ~~{result['user_answer']}~~")
                st.markdown(f"- Correct Answer: **{result['correct_answer']}**")

        analysis_prompt=ChatPromptTemplate.from_template(
                """You are an expert JEE mentor.
                A student has just taken a test on the topic(s): {topic}.
                
                Here are their results:
                {test_results}

                Analyze the student's performance.
                - List the concepts/questions they answered correctly (strengths).
                - List the concepts/questions they answered incorrectly (weaknesses).
                - Suggest improvement strategies for weak areas.

                Give the answer in well-structured markdown.
                """
            )
        analysis_chain=analysis_prompt|llm
        analysis=analysis_chain.invoke({"topic":topic,"test_results":test_results})
        st.subheader("Performance Analysis")
        st.markdown(analysis.content)


with st.form("jee_questionnaire"):
    st.subheader("Subject Knowledge")

    physics = st.slider("How confident are you in Physics?", 1, 5, 3)
    chemistry = st.slider("How confident are you in Chemistry?", 1, 5, 3)
    math = st.slider("How confident are you in Mathematics?", 1, 5, 3)

    st.subheader("Study Habits")
    hours = st.number_input("How many hours do you study daily?", min_value=0, max_value=24, value=4)
    resources = st.text_input("What study resources do you use (books, coaching, online)?")
    
    mt_1=st.number_input("Your score in your last mock test?", min_value=-300, max_value=300, value=0)
    mt_2=st.number_input("Your score in your second last mock test?", min_value=-300, max_value=300, value=0)
    mt_3=st.number_input("Your score in your third last mock test?", min_value=-300, max_value=300,value=0)
    mt_average=(mt_1+mt_2+mt_3)/3.0

    st.subheader("Mindset & Time Management")
    stress = st.slider("Stress level during preparation (1=low, 5=high)", 1, 5, 3)
    sleep=st.number_input("How many hours do you sleep while preparing for JEE?",min_value=0,max_value=24,value=12)
    time_mgmt = st.radio("How do you rate your time management?", ["Poor", "Average", "Good", "Excellent"])

    submitted = st.form_submit_button("Generate SOCA Analysis")

if submitted:
    with st.spinner("Analyzing your responses with AI..."):
        user_response=f"""
        Physics:{physics}/5
        Chemistry:{chemistry}/5
        Mathematics:{math}/5
        Study hours:{hours}
        Last three Mock Test Average:{mt_average}/300
        Stress:{stress}/5
        Sleep:{sleep}
        Time Management:{time_mgmt}
        """

        chat_prompt=ChatPromptTemplate.from_messages(
            [
                ("system","You are an AI mentor for JEE students. Generate a structured SOCA Analysis."),
                ("user",
                 """Based on the following questionnaire responses, create a SOCA analysis.Mock Test Average is out of 300 and not 100

                    Responses:
                    {responses}

                    Format strictly as:

                    **Strengths:**

                    **Opportunities:**

                    **Challenges:**

                    **Action Plan:**
                 """
                )
            ]
        )

        chain=chat_prompt|llm

        results=chain.invoke({"responses":user_response})

        st.success("SOCA Analysis Generated")
        st.markdown(results.content)



        def create_pdf_from_markdown(markdown_text: str) -> bytes:
            html = markdown2.markdown(markdown_text)

            # Create in-memory PDF
            pdf_buffer = io.BytesIO()
            pisa.CreatePDF(io.StringIO(html), dest=pdf_buffer)
            pdf_buffer.seek(0)
            return pdf_buffer.read()

        pdf_data = create_pdf_from_markdown(results.content)

        st.download_button(
            label="Download Your SOCA Results",
            data=pdf_data,
            file_name="soca_analysis.pdf",
            mime="application/pdf"
        )
