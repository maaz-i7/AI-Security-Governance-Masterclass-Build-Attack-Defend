from __future__ import annotations

from pathlib import Path

import streamlit as st

from config import settings
from document_loader import SUPPORTED_EXTENSIONS
from rag_pipeline import DocumentRAGPipeline

st.set_page_config(
    page_title="Document RAG Assistant",
    page_icon="📄",
    layout="wide",
)


@st.cache_resource
def get_pipeline() -> DocumentRAGPipeline:
    return DocumentRAGPipeline()


pipeline = get_pipeline()
settings.upload_dir.mkdir(parents=True, exist_ok=True)

st.title("📄 Document-Based RAG Assistant")
st.caption(
    "Section 5 Lab: load documents, create embeddings, retrieve relevant chunks, and answer with grounded context."
)

with st.sidebar:
    st.header("Lab Settings")
    st.write(f"**Provider:** `{settings.llm_provider}`")

    if settings.llm_provider == "ollama":
        st.write(f"**Chat model:** `{settings.ollama_chat_model}`")
        st.write(f"**Embedding model:** `{settings.ollama_embedding_model}`")
        st.info(
            "Default mode uses local Ollama (`smollm` + `embeddinggemma`). "
            "If a model is missing, pull it from your terminal first."
        )
    else:
        st.write(f"**Chat model:** `{settings.gemini_chat_model}`")
        st.write(f"**Embedding model:** `{settings.gemini_embedding_model}`")
        st.info(
            "Gemini mode (`gemini-3.1-flash-lite` + `gemini-embedding-2`) is enabled from your .env file."
        )

    st.divider()
    st.write(f"**Chunks indexed:** {pipeline.vector_store.count()}")
    sources = pipeline.vector_store.sources()
    if sources:
        st.write("**Sources:**")
        for source in sources:
            st.caption(Path(source).name)

    if st.button("Clear local vector store"):
        pipeline.clear_index()
        st.cache_resource.clear()
        st.success("Vector store cleared. Refreshing app...")
        st.rerun()

left, right = st.columns([0.42, 0.58], gap="large")

with left:
    st.subheader("1. Ingest documents")
    st.markdown(
        "Use the sample docs first, then upload your own `.txt`, `.md`, or `.pdf` files."
    )

    if st.button("Ingest sample_docs folder"):
        with st.spinner("Chunking documents and creating embeddings..."):
            try:
                results = pipeline.ingest_folder("sample_docs")
                for result in results:
                    st.success(f"Indexed {result.chunks_added} chunks from {Path(result.source).name}")
                st.rerun()
            except Exception as exc:  # noqa: BLE001 - beginner lab UI should show clear errors
                st.error(str(exc))

    uploaded_files = st.file_uploader(
        "Upload documents",
        type=[extension.lstrip(".") for extension in SUPPORTED_EXTENSIONS],
        accept_multiple_files=True,
    )

    if uploaded_files and st.button("Ingest uploaded files"):
        with st.spinner("Saving files, chunking text, and creating embeddings..."):
            for uploaded_file in uploaded_files:
                destination = settings.upload_dir / uploaded_file.name
                destination.write_bytes(uploaded_file.getbuffer())
                try:
                    result = pipeline.ingest_file(destination)
                    st.success(
                        f"Indexed {result.chunks_added} chunks from {uploaded_file.name}"
                    )
                except Exception as exc:  # noqa: BLE001
                    st.error(f"Could not ingest {uploaded_file.name}: {exc}")
            st.rerun()

with right:
    st.subheader("2. Ask questions")
    default_question = "What is retrieval-augmented generation?"
    question = st.text_input("Question", value=default_question)
    top_k = st.slider("Number of retrieved chunks", min_value=1, max_value=8, value=settings.top_k)

    if st.button("Ask RAG assistant", type="primary"):
        with st.spinner("Embedding question, retrieving chunks, and generating answer..."):
            try:
                rag_answer = pipeline.ask(question, top_k=top_k)
                st.markdown("### Answer")
                st.write(rag_answer.answer)

                st.markdown("### Retrieved context")
                for index, result in enumerate(rag_answer.results, start=1):
                    record = result.record
                    with st.expander(
                        f"Source {index}: {Path(record.source).name} | Chunk {record.chunk_index} | Score {result.score:.4f}"
                    ):
                        st.write(record.text)
            except Exception as exc:  # noqa: BLE001 - beginner lab UI should show clear errors
                st.error(str(exc))

st.divider()
st.markdown(
    "**Teaching boundary:** This lab builds the RAG app. Section 6 will attack and secure it with malicious PDFs, context isolation, and trust rules."
)