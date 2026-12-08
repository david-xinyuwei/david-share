# Chinese-PII-With-Azure-Speech-Service

Author: Xinyu Wei · [中文](README-CN.md) · back to the [Speech-Models-on-Azure README](../README.md)

Reference links:

*https://github.com/microsoft/presidio*

*https://huggingface.co/spaces/presidio/presidio_demo/tree/main*


## Requirements

In generative AI, data anonymization is a critical step, and PII is the most important part of it: the information we send to a cloud LLM service should contain no sensitive or private data.

Personally Identifiable Information (PII) is any data that can be used to identify a person. All information related to a person, directly or indirectly, counts as PII, for example a person's name, email address, phone number, bank account number and government-issued ID number. Today many organizations collect, store and process PII.

Azure Language Service can filter out PII, but it cannot restore the sensitive information after the LLM has processed the text (when the LLM's output comes back to the local side, it may need to be restored to its pre-anonymization form for business use). Microsoft's open-source Presidio project can both filter and restore PII.

<img src="3.png" width="900" alt="Image text">

Presidio can work with many open-source models to handle PII. For Chinese, however, our tests showed that Presidio + Azure Language gives the best results; the other open-source models all fall short in one way or another (English does not have this problem). Azure Language can be deployed in China 21V and Azure Global.

## Presidio + Azure Language results

Input (in Chinese, translated here):

My name is Sun Wukong. I'm actually a good monkey. A man named Rulai says I'm a bad monkey, but he is the real bad guy. My phone number is 1234456768 and my bank card number is 31212122112. My email is wukong.sun@xiyouji.com. If you have scripture-fetching business, feel free to contact me by phone or email.

<img src="1.webp" width="900" alt="Image text">

*The same test with English input:*

*Input*

*My name is Sun Wukong, in fact, I am a good monkey, the name of Rudra said I am a bad monkey, in fact, he is the bad guy, my phone number is 1234456768, the bank card is 31212122112. My email wukongsun@journey2thewest.com. There is the business of fetching the scriptures welcome to contact me by phone or email.*

<img src="2.webp" width="900" alt="Image text">

## Run the demo

Download all files in the code directory to your machine:


Run the following commands:
pip install -r requirements

streamlit run --server.address 0.0.0.0 presidio_streamlit.py

Then open the VM's domain name and port in a browser.
