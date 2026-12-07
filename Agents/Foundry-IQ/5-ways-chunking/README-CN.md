# 分块的五个级别

[![Area: Agents](https://img.shields.io/badge/Area-Agents-0078D4)](../../README.md) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](readme.md) | **中文**

本文先介绍五种分块方法的原理，再给出代码实现。

## 在 Azure 上运行

这里演示的分块技术面向 **Azure AI Search** 的索引流水线。

| 项目 | 说明 |
|---|---|
| **Azure 服务** | [Azure AI Search](https://learn.microsoft.com/en-us/azure/search/) |
| **使用场景** | 面向 RAG / 向量检索的文档分块策略 |
| **计算资源** | 不需要 GPU VM，任何装有 Python 的机器都能运行 |


## 五级分块的实现原理

### 第 1 级：固定大小分块

#### 说明


固定大小分块是最简单的文本切分方法之一。它按固定的字符数把文本切成块，不考虑文本的内容和结构。

#### 实现方式


这种方法实现简单，按指定的字符数切分文本。例如，把每块的上限设为 100 个字符，文本就会直接按每段 100 个字符切开。

#### 优点



- 实现简单，适合对文本结构要求不高的场景。

#### 缺点



- 可能在不合适的位置切开（例如单词或句子中间），导致语义不完整，影响后续处理。

#### 示例


假设有这样一段文本：

```
This is the first paragraph. This sentence is a bit long and needs to be split.  
This is the second paragraph. It also needs to be split.  
```


如果把每块的上限设为 20 个字符，结果可能是：

```
Chunk 1: This is the first pa    
Chunk 2: ragraph. This senten    
Chunk 3: ce is a bit long and   
Chunk 4: needs to be split.  
```


可以看到，切分点落在了单词和句子中间，语义因此不完整。

### 第 2 级：递归分块

#### 说明


递归分块会考虑文本的结构，通过逐层迭代把文本切成更小的块。它使用一组分隔符（例如段落、句子、单词等）逐步切分文本。

#### 实现方式


先用较大的分隔符（例如段落）切分。如果切出的块仍然太大，再改用较小的分隔符（例如句子），依此类推，直到块的大小符合要求。

#### 优点

- 能更好地保留文本的结构和语义关系，避免在不合适的位置切开。

#### 缺点

- 实现相对复杂，需要处理多级分隔符和递归调用。

#### 示例


假设有这样一段文本：

```
This is the first paragraph. This sentence is a bit long and needs to be split.  
This is the second paragraph. It also needs to be split.  
```


递归分块的过程：

**第 1 步**：用段落分隔符 "\n\n" 切分，得到两个段落：

```
Paragraph 1: This is the first paragraph. This sentence is a bit long and needs to be split.  
Paragraph 2: This is the second paragraph. It also needs to be split.  
```


**第 2 步**：检查每个段落的长度。如果段落 1 仍然太长，就用句子分隔符 "." 切分：

```
Sentence 1: This is the first paragraph.  
Sentence 2: This sentence is a bit long and needs to be split.  
```


**第 3 步**：检查每个句子的长度。如果句子 2 仍然太长，就用单词分隔符 " " 切分：

```
Word 1: This sentence is a bit long   
Word 2: and needs to be split.  
```


通过这种逐层切分，递归分块既能把文本切成大小合适的块，又能保持语义完整。

### 第 3 级：基于文档的分块

#### 说明


基于文档的分块按文档的自然结构（例如章节、段落、标题等）切分文本。这种方法特别适合书籍、报告、论文这类结构化文档。

#### 实现方式


识别文档中的自然分隔标记（例如章节标题、段落标记等），据此切分文本。

#### 优点

- 保留文档的自然结构，适合结构化文档。
- 切分点通常落在自然的语义边界上，能保持文本的完整性。

#### 缺点

- 依赖文档结构，适用范围有限。
- 对非结构化文本效果较差。

#### 示例
假设有这样一篇文章：

```
# Chapter 1    
This is the content of the first chapter.  
# Chapter 2    
This is the content of the second chapter.  
```


基于文档的分块过程：

1. **识别章节标题**：用 "#" 作为章节标题的标记。

2. **切分文本**：按章节标题切分文本。

   结果：

```
Chunk 1: Chapter 1\nThis is the content of the first chapter.  
Chunk 2: Chapter 2\nThis is the content of the second chapter.  
```



### 第 4 级：语义分块

#### 说明


语义分块是一种高级的文本切分方法。它根据语义内容和上下文关系切分文本，而不是只看字符数或固定的分隔符。

#### 实现方式


用 embedding 把文本转换成向量表示，再计算这些向量之间的相似度，据此确定切分点。

#### 优点



- 保留文本中的语义关系，提升信息检索和处理的效果。
- 适用于各类文本，尤其是结构复杂的文本。

#### 缺点



- 需要计算 embedding 和相似度，计算量大。
- 依赖预训练语言模型，可能需要大量计算资源。

#### 示例


假设有这样一段文本：

```
Machine learning is a type of artificial intelligence. It enables computers to learn and improve from data. Deep learning is a subfield of machine learning, using neural networks for complex data analysis.  
```


语义分块的过程：

1. **文本嵌入**：把文本转换成 embedding 向量。

2. **计算相似度**：计算各个句子之间的相似度分数。

3. **确定切分点**：根据相似度分数找出切分点。

   假设相似度分数如下：

- 句子 1 和句子 2 的相似度高

- 句子 2 和句子 3 的相似度低

  根据相似度分数，可以把文本切成两块：

```
Chunk 1: Machine learning is a type of artificial intelligence. It enables computers to learn and improve from data.  
Chunk 2: Deep learning is a subfield of machine learning, using neural networks for complex data analysis.  
```



### 第 5 级：Agentic 分块

#### 说明


Agentic 分块用大语言模型（LLM）动态决定文本的切分策略。它依靠 LLM 的智能和上下文理解能力，按具体任务和上下文决定怎样切分文本。

#### 实现方式


让 LLM 充当“智能体”，由它分析文本，并按需生成或调整分块策略。

#### 优点



- 利用 LLM 的智能和上下文理解能力，动态调整分块策略。
- 适用于各类文本和任务，可以按具体需求调整。

#### 缺点



- 依赖 LLM 做分析，计算量大。
- 实现过程相对复杂，需要整合多种技术和方法。

![图片](images/wx-01b1fb2065e0.webp)


## 分块代码
*https://github.com/FullStackRetrieval-com/RetrievalTutorials.git* 中的原始 jupyter 文件有不少问题，比如缺少 python 包、版本不匹配等。

所以我自己写了一段代码，实现第 5 级：Agentic 分块。

我的 python 代码：
```
import uuid  
import requests  
from langchain_core.prompts import ChatPromptTemplate  
  
class AgenticChunker:  
    def __init__(self):  
        self.chunks = {}  
        self.id_truncate_limit = 5  
  
        self.generate_new_metadata_ind = True  
        self.print_logging = True  
  
        # Azure OpenAI 配置信息  
        self.endpoint = "https://<your-resource>.openai.azure.com/openai/deployments/YOUR-DEPLOYMENT/chat/completions?api-version=2024-02-15-preview"  
        self.api_key = "***"  
  
    def _invoke_llm(self, prompt):  
        headers = {  
            "Content-Type": "application/json",  
            "api-key": self.api_key  
        }  
        data = {  
            "messages": [{"role": "user", "content": prompt}],  
            "max_tokens": 100,  
            "temperature": 0  
        }  
        response = requests.post(self.endpoint, headers=headers, json=data)  
        response.raise_for_status()  
        return response.json()['choices'][0]['message']['content'].strip()  
  
    def add_propositions(self, propositions):  
        for proposition in propositions:  
            self._add_proposition_to_chunk(proposition)  
  
    def _add_proposition_to_chunk(self, proposition):  
        chunk_id = str(uuid.uuid4())[:self.id_truncate_limit]  
        self.chunks[chunk_id] = {  
            'propositions': [proposition],  
            'summary': self._update_chunk_summary({'propositions': [proposition], 'summary': ''})  
        }  
  
    def _update_chunk_summary(self, chunk):  
        PROMPT = ChatPromptTemplate.from_messages(  
            [  
                (  
                    "system",  
                    """  
                    You are the steward of a group of chunks which represent groups of sentences that talk about a similar topic  
                    A new proposition was just added to one of your chunks, you should generate a very brief 1-sentence summary which will inform viewers what a chunk group is about.  
  
                    A good summary will say what the chunk is about, and give any clarifying instructions on what to add to the chunk.  
  
                    You will be given a group of propositions which are in the chunk and the chunks current summary.  
  
                    Your summaries should anticipate generalization. If you get a proposition about apples, generalize it to food.  
                    Or month, generalize it to "date and times".  
  
                    Example:  
                    Input: Proposition: Greg likes to eat pizza  
                    Output: This chunk contains information about the types of food Greg likes to eat.  
  
                    Only respond with the chunk new summary, nothing else.  
                    """,  
                ),  
                ("user", "Chunk's propositions:\n{proposition}\n\nCurrent chunk summary:\n{current_summary}"),  
            ]  
        )  
  
        prompt = PROMPT.format(proposition="\n".join(chunk['propositions']), current_summary=chunk['summary'])  
        new_chunk_summary = self._invoke_llm(prompt)  
  
        return new_chunk_summary  
  
    def pretty_print_chunks(self):  
        for chunk_id, chunk in self.chunks.items():  
            print(f"Chunk ID: {chunk_id}")  
            print(f"Propositions: {chunk['propositions']}")  
            print(f"Summary: {chunk['summary']}\n")  
  
    def pretty_print_chunk_outline(self):  
        for chunk_id, chunk in self.chunks.items():  
            print(f"Chunk ID: {chunk_id} - Summary: {chunk['summary']}")  
  
    def get_chunks(self, get_type='list_of_strings'):  
        if get_type == 'list_of_strings':  
            return [f"Chunk ID: {chunk_id}, Summary: {chunk['summary']}" for chunk_id, chunk in self.chunks.items()]  
        return self.chunks  
  
if __name__ == "__main__":  
    ac = AgenticChunker()  
  
    propositions = [  
        'The month is October.',  
        'The year is 2023.',  
        "One of the most important things that I didn't understand about the world as a child was the degree to which the returns for performance are superlinear.",  
        'Teachers and coaches implicitly told us that the returns were linear.',  
        "I heard a thousand times that 'You get out what you put in.'",  
    ]  
      
    ac.add_propositions(propositions)  
    ac.pretty_print_chunks()  
    ac.pretty_print_chunk_outline()  
    print(ac.get_chunks(get_type='list_of_strings'))  

```
运行结果：
```
Chunk ID: 779b4
Propositions: ['The month is October.']
Summary: This chunk contains information about dates and times.

Chunk ID: 24891
Propositions: ['The year is 2023.']
Summary: This chunk contains information about dates and times.

Chunk ID: b7383
Propositions: ["One of the most important things that I didn't understand about the world as a child was the degree to which the returns for performance are superlinear."]
Summary: This chunk contains reflections on understanding the complexities of performance and its rewards.

Chunk ID: 152b9
Propositions: ['Teachers and coaches implicitly told us that the returns were linear.']
Summary: This chunk contains information about the implicit messages from teachers and coaches regarding performance expectations.

Chunk ID: e89cc
Propositions: ["I heard a thousand times that 'You get out what you put in.'"]
Summary: This chunk contains information about the principle of effort and reward.

Chunk ID: 779b4 - Summary: This chunk contains information about dates and times.
Chunk ID: 24891 - Summary: This chunk contains information about dates and times.
Chunk ID: b7383 - Summary: This chunk contains reflections on understanding the complexities of performance and its rewards.
Chunk ID: 152b9 - Summary: This chunk contains information about the implicit messages from teachers and coaches regarding performance expectations.
Chunk ID: e89cc - Summary: This chunk contains information about the principle of effort and reward.
['Chunk ID: 779b4, Summary: This chunk contains information about dates and times.', 'Chunk ID: 24891, Summary: This chunk contains information about dates and times.', 'Chunk ID: b7383, Summary: This chunk contains reflections on understanding the complexities of performance and its rewards.', 'Chunk ID: 152b9, Summary: This chunk contains information about the implicit messages from teachers and coaches regarding performance expectations.', 'Chunk ID: e89cc, Summary: This chunk contains information about the principle of effort and reward.']
```




参考：https://github.com/FullStackRetrieval-com/RetrievalTutorials.git
