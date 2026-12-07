# Budget Forcing for Thinking Models

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../../README.MD) ![Type: Code](https://img.shields.io/badge/Type-Code-2E7D32) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **Author**: Xinyu Wei (魏新宇) — Microsoft AI Lead Senior System Engineer

**English** | [中文](README-CN.md)

**1. When does a model stop generating tokens during inference?**


- The output reaches the maximum generation length (max_tokens).
- The model emits a stop marker (stop token/EOS token) before reaching max_tokens.



Why would a model emit a stop marker (stop token/EOS token) "early"? At every inference step the model picks the next most likely token from its vocabulary, and the candidates include ordinary words as well as the special stop marker. If the model "feels" that the text so far is complete enough, it may predict the stop marker. Specific reasons include:

1. The model infers that the answer is finished. During training the model has seen a huge number of question–answer pairs and document fragments, and it learns when a piece of text "should end". If the text it has generated already expresses a complete answer, it may predict the stop marker to wrap up.
2. Hints in the prompt. Some prompts contain instructions such as "please answer briefly", or their examples end their answers quickly, which makes the model likely to emit the stop marker while the answer is still fairly short.
3. Randomness (sampling). With sampling-based inference (for example temperature > 0), there is some probability that the model samples the EOS/stop marker early. This is not necessarily an "intentional" ending; the marker simply gets sampled from the current token distribution.
4. Coherence. If the model has nothing better to add, emitting the stop marker may simply be the more probable continuation under the data distribution.



**2. What is Budget Forcing?**

**Budget Forcing is** a method for controlling a model's "thinking time" at inference time. By capping or extending the number of tokens spent on "thinking" (intermediate reasoning), it makes the model spend more or less "compute budget" on reasoning before it answers.



Concretely, it replaces the stop token the model produces with "Wait" and feeds the generated content back as input so that inference continues in a loop. This forces the model to think a few more steps instead of producing the final answer in one go. It is more flexible than other length-control or sampling methods, and it gives the model a chance to reason more accurately without adding much compute cost.



Generally, when a large model answers a question, it first reasons internally (possibly producing a stretch of "intermediate thinking" you don't see) and then gives the final answer. Budget Forcing works like this: when the model generates a stop marker (the special token that ends the answer), it does not let the model actually stop. Instead it replaces the stop marker with "Wait" (so the model keeps thinking), feeds everything generated so far back in, lets the model continue reasoning and generate new content, replaces the next stop marker with "Wait" again, and repeats this until a set number of rounds or a text length is reached. This way we can dynamically make the model "think a few more steps" at inference time (generate more intermediate reasoning text) instead of jumping straight to a conclusion. To some extent this improves the quality or depth of its answers, without spending much extra compute.



**3. Strengths and limitations of Budget Forcing**

Budget Forcing does not directly improve a model's knowledge or reasoning ability, but it has practical value in the following situations:

• Keeping the model from stopping too early, for multi-step reasoning or long answers. If the model often stops after a sentence or two by default and you want it to "say more", Budget Forcing can intercept the stop marker and make the model keep generating. • Debugging and observing the model's "intermediate thoughts" or "chain of thought". You can use "Wait" as a signal to have the model produce part of its intermediate reasoning first and then write the next step. It does not make the reasoning more "correct" by itself, but it helps you understand or control the generation process.

 • Some applications need a specific format or sectioned output, and the model stops partway through. Here, too, Budget Forcing can insert "Wait" where needed so the model writes all the sections.



So Budget Forcing is mainly a way to control generation at inference time, not a way to raise the model's underlying ability or depth of knowledge. If your use case does not need to force the model to "write more" or to insert extra content midway, you probably don't need Budget Forcing.



So is Budget Forcing more effective for reasoning models?

In general, Budget Forcing helps more where a model needs multi-step reasoning and chain-of-thought, but it is not "always more effective for reasoning models". Here is why:

1. Multi-step reasoning needs longer output. When a model already reasons well but tends to emit the stop marker before its answer is complete, Budget Forcing helps it "not stop too soon", so it outputs more intermediate steps or a more complete explanation.

2. No guarantee of "more correct" or "more logical". Budget Forcing makes the model write more, but writing more does not mean reasoning more precisely. If the model's weights or training data lack the depth of knowledge or the logical ability, forcing it to keep going will not magically improve reasoning quality; the output may just become verbose or drift off topic.

3. Focus on conversation style, format control or observable intermediate reasoning. In some applications (for example, having the model write out its intermediate reasoning before reaching a conclusion), Budget Forcing gives developers finer control over the generation process, which is useful when analyzing or debugging a model.

   

   Therefore, if your model is a reasoning model or you want it to output more intermediate reasoning, Budget Forcing can make its answers fuller and more "explicit" to some extent. But it cannot make up for a model's lack of knowledge or logical reasoning; that still depends on the model's own ability.