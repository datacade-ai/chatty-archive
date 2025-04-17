from tempfile import SpooledTemporaryFile
from langchain_community.document_loaders import WebBaseLoader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings,ChatOpenAI
from uuid import uuid4
from src.common.database import get_vector_store
from typing import List
import fitz
from langchain_core.prompts import PromptTemplate
from langchain_mongodb.vectorstores import MongoDBAtlasVectorSearch
from pydantic_ai import Agent
class RAGStore:
  def __init__(self, metadata:dict = {}, vector_store:MongoDBAtlasVectorSearch=None):
    self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.3)
    self.metadata = metadata
    self.embeddings_model = OpenAIEmbeddings(model="text-embedding-3-large")
    self.vector_store = vector_store  # Accept vector_store as parameter
    self.document_splits:List[Document] = []
  
  @classmethod
  async def create(cls, metadata:dict = {}):
    """Async factory method to create a RAGStore instance with initialized vector store."""
    vector_store = await get_vector_store()
    return cls(metadata=metadata, vector_store=vector_store)
  
  def _contextualize_chunks(
      self,
      chunk: Document, 
      full_documents: List[Document]
      ) -> Document:
    prompt_template = PromptTemplate.from_template("""
    Given a document and a small chunk extracted from it, rewrite the chunk in a way that:
    - Keeps the original meaning.
    - Ensures clarity when read independently.
    - Preserves key details.
    - Remains as concise as possible.
    - ONLY return text, no markdown or other formatting. just the chunk with context.  

    ## Full Document:
    {full_document}

    ## Chunk:
    {chunk}
    """)

    full_context = "\n\n".join(doc.page_content for doc in full_documents)
    
    # Generate response
    response = self.llm.invoke(
        prompt_template.format(
            full_document=full_context,
            chunk=chunk.page_content
        )
    )

    doc = Document(page_content=response.content, metadata=chunk.metadata)
    for key, value in self.metadata.items():
        doc.metadata[key] = value
    
    return doc
  
  def _contextualize_and_extend(
      self,
      chunks:List[Document],
      full_documents:List[Document]
      ):
    
    contextualized_chunks = [self._contextualize_chunks(chunk,full_documents) for chunk in chunks]
    
    self.document_splits.extend(contextualized_chunks)
    
    return contextualized_chunks


  def load_websites(self,urls) -> List[Document]:
    loader = WebBaseLoader(web_path=urls)
    docs = loader.load()
    
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=100)
    all_splits = text_splitter.split_documents(docs)
    
    return self._contextualize_and_extend(all_splits,docs)
  
  def load_pdf(self, file: SpooledTemporaryFile) -> List[Document]:
    doc = fitz.open(stream=file.read(), filetype="pdf")
    text = "\n".join([page.get_text() for page in doc])
    
    document = Document(page_content=text)
    
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=100)
    all_splits = text_splitter.split_documents([document])
    
    return self._contextualize_and_extend(all_splits,[document])

  def load_txt(self, file: SpooledTemporaryFile) -> List[Document]:
      text = file.read()
      document = Document(page_content=text)
      
      text_splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=100)
      all_splits = text_splitter.split_documents([document])
      
      return self._contextualize_and_extend(all_splits,[document])
  
  async def load_documents(self):
    uuids = [str(uuid4()) for _ in range(len(self.document_splits))]
    await self.vector_store.aadd_documents(documents=self.document_splits, ids=uuids)

    agent = Agent(
      model="groq:llama-3.3-70b-versatile",
      system_prompt=(
        "You are a helpful assistant that summarizes documents given in a short single sussinct summary of the documents."
        "The summary should be no more than 100 words."
        "The summary should be in the same language as the documents."
        ),
      )
    splits_string = "\n\n".join([doc.page_content for doc in self.document_splits])

    summary = await agent.run(
      user_prompt=f"Summarize the following documents: {splits_string}"
    )

    return summary
