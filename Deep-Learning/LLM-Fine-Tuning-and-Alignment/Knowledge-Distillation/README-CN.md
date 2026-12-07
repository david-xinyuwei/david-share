# 知识蒸馏

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../../README.MD) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](readme.md) | **中文**

本仓库介绍蒸馏与其他几种技术的区别，以及蒸馏的实现架构和代码。


## 蒸馏/SFT/量化/剪枝

| 方法 | 特点 | 优点 | 缺点 | 区别 | 适用场景 |
| ------------ | ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ |
| 量化 | 把模型参数从高精度（例如 32 位浮点）转换为低精度（例如 8 位整数） | 显著减小模型体积和计算需求，提高推理速度，降低功耗 | 可能导致准确率下降，在极端量化时尤其明显 | 通过降低参数精度来减少计算和存储需求 | 移动设备、嵌入式系统、边缘计算等对计算资源和功耗敏感的场景 |
| 剪枝 | 去掉模型中不重要或冗余的参数、神经元 | 减小模型体积和计算复杂度，提高推理速度 | 需要额外的剪枝和微调步骤，可能导致准确率下降 | 通过去掉不重要的参数或神经元来降低模型复杂度 | 需要在保持模型性能的同时减少计算资源的场景，例如实时应用和嵌入式系统 |
| 蒸馏 | 训练一个较小的“学生”模型，模仿较大的“教师”模型的行为 | 显著减小模型体积和计算需求，同时保持较高的准确率 | 需要额外的教师模型训练步骤，学生模型可能无法完全达到教师模型的性能 | 通过知识迁移，让较小的模型达到接近较大模型的性能 | 需要在资源受限环境中部署高性能模型的场景，例如移动设备和 IoT 设备 |
| 微调 | 在预训练模型上做少量训练，使其适应新任务或新数据 | 能快速适应新任务，节省训练时间和计算资源 | 需要预训练模型；新任务与预训练任务差异很大时，可能无法完全适应 | 在预训练模型上做少量训练，使其适应新任务或新数据 | 需要快速适应新任务或新数据的场景，例如迁移学习和小样本学习 |

### 详细说明：



#### 量化

- **特点**：把模型参数从高精度（例如 32 位浮点）转换为低精度（例如 8 位整数）。
- **优点**：显著减小模型体积和计算需求，提高推理速度，降低功耗。
- **缺点**：可能导致准确率下降，在极端量化时尤其明显。
- **区别**：通过降低参数精度来减少计算和存储需求。
- **适用场景**：适合移动设备、嵌入式系统、边缘计算等对计算资源和功耗敏感的场景。

#### 剪枝

- **特点**：去掉模型中不重要或冗余的参数、神经元。
- **优点**：减小模型体积和计算复杂度，提高推理速度。
- **缺点**：需要额外的剪枝和微调步骤，可能导致准确率下降。
- **区别**：通过去掉不重要的参数或神经元来降低模型复杂度。
- **适用场景**：适合需要在保持模型性能的同时减少计算资源的场景，例如实时应用和嵌入式系统。

#### 蒸馏

- **特点**：训练一个较小的“学生”模型，模仿较大的“教师”模型的行为。
- **优点**：显著减小模型体积和计算需求，同时保持较高的准确率。
- **缺点**：需要额外的教师模型训练步骤，学生模型可能无法完全达到教师模型的性能。
- **区别**：通过知识迁移，让较小的模型达到接近较大模型的性能。
- **适用场景**：适合需要在资源受限环境中部署高性能模型的场景，例如移动设备和 IoT 设备。

#### 微调

- **特点**：在预训练模型上做少量训练，使其适应新任务或新数据。

- **优点**：能快速适应新任务，节省训练时间和计算资源。

- **缺点**：需要预训练模型；新任务与预训练任务差异很大时，可能无法完全适应。

- **区别**：在预训练模型上做少量训练，使其适应新任务或新数据。

- **适用场景**：适合需要快速适应新任务或新数据的场景，例如迁移学习和小样本学习。





## 知识蒸馏

知识蒸馏是一种机器学习技术：把知识从更大、更复杂的模型（通常称为“教师”模型）迁移到更小、更简单的模型（称为“学生”模型）。这样，学生模型能达到接近教师模型的性能，同时效率更高，需要的计算资源也更少。

![图片](images/wx-f23b2e488dd0.webp)

知识蒸馏的工作原理如下：

1. **训练教师模型**：在数据集上训练一个大型神经网络，这个网络通常也很复杂。由于规模大、结构复杂，它能达到很高的准确率，但计算成本通常也很高。

2. **训练学生模型**：学生模型更小、更简单。训练时，不仅要让它预测原始标签，还要让它模仿教师模型的某些行为，例如匹配教师模型的输出概率（软目标）或中间特征表示。

3. 损失函数

   ：训练学生模型时，损失函数通常由两部分组成：

   - 一部分衡量学生模型的预测与实际标签（硬目标）之间的差异。
   - 另一部分衡量学生模型输出与教师模型输出之间的某种差异（例如 KL 散度），帮助学生模型逼近教师模型的行为。

4. **优点**：蒸馏得到的学生模型虽然更小，但往往能保留教师模型的大部分准确率，因此适合部署在资源受限的环境中，例如移动设备或嵌入式系统。

5. **应用**：知识蒸馏已用于计算机视觉、自然语言处理、语音识别等多个领域。要把复杂模型部署到算力、内存或能耗受限的环境时，它尤其有价值。

   总的来说，知识蒸馏是一种很有价值的机器学习技术，能在不明显牺牲性能的前提下提高模型效率。

   **概念与方法**

   知识蒸馏采用双模型架构：“教师”是预测能力很强的大型深度网络，“学生”是更小、更简单的网络。基本思路是把“知识”从教师模型迁移到学生模型。这种知识迁移不只是复制输出，还要教学生模型模仿教师模型内部的处理过程。

   整个过程从训练教师模型开始，先让它达到最佳性能。教师模型训练好之后，学生模型同时从原始训练数据和教师模型生成的输出中学习。这些输出通常称为“软目标”，它们包含教师模型对数据分布的认识，所以比硬标签提供的信息更丰富。

   学生模型的训练使用定制的损失函数，通常包含两部分：一部分衡量学生模型相对实际标签的准确度，另一部分量化学生模型输出与教师模型输出的相似度，常用 Kullback-Leibler 散度这类度量。

   **优点**

   首先，蒸馏让高性能模型可以部署到计算资源、内存或电力有限的环境中。例如，从强大网络蒸馏出的小模型可以部署在移动设备、IoT 设备上，或用于边缘计算。

   其次，蒸馏模型推理更快、能耗更低，这对实时应用和电池续航有限的设备至关重要。蒸馏还能简化模型：学生网络更容易理解和修改，性能又接近复杂的教师模型。

   **实际应用**

   知识蒸馏已广泛应用于 AI 的各个领域：

- **计算机视觉**：在图像分类、目标检测等任务中，蒸馏模型保持准确率的同时明显更快、更轻量，适合移动应用或自主设备。

- **自然语言处理**：蒸馏可以把高效的语言模型部署到手持设备上，语言类应用不必一直与服务器通信，也能提供更好的用户体验。

- **语音识别**：借助蒸馏，可以在智能手机和智能家居设备上部署稳健的语音识别系统，即使离线也能保证隐私和功能。

  **挑战与注意事项**

  知识蒸馏好处很多，但也有挑战。教师-学生架构怎么选、损失函数里各部分怎么平衡、softmax 温度等其他超参数怎么调，都关系到蒸馏能否成功。这些环节出了错，学生模型的性能可能不理想，或者没能从教师模型那里学到足够的东西。

  此外，学生模型有过拟合教师模型输出的风险，可能因此继承教师模型的偏差或错误。实践中必须做好充分验证，必要时结合正则化、数据增强等技术，让学生模型有效泛化。

## 知识蒸馏代码

```
from tensorflow.keras.optimizers import Adam  
  
# Generate a synthetic dataset  
X, y = make_classification(n_samples=1000, n_features=20, n_informative=15, n_classes=3)  
y_cat = to_categorical(y)  
  
# Split into train and test sets  
X_train, X_test, y_train, y_test = train_test_split(X, y_cat, test_size=0.2, random_state=42)  
  
# Build and train the teacher model  
teacher = Sequential([  
    Input(shape=(20,)),  
    Dense(128, activation='relu'),  
    Dense(64, activation='relu'),  
    Dense(3, activation='softmax')  
])  
teacher.compile(optimizer='adam', loss='categorical_crossentropy', metrics=['accuracy'])  
teacher.fit(X_train, y_train, epochs=20, verbose=0)  
  
# Build the student model  
student = Sequential([  
    Input(shape=(20,)),  
    Dense(32, activation='relu'),  
    Dense(3, activation='softmax')  
])  
  
# Define distillation parameters  
temperature = 2.0  
alpha = 0.5  
cce = CategoricalCrossentropy()  
  
# Custom training loop for distillation  
optimizer = Adam()  
  
@tf.function  
def train_step(x, y_true):  
    with tf.GradientTape() as tape:  
        # Student predictions  
        y_pred = student(x, training=True)  
        # Teacher predictions  
        y_teacher = teacher(x, training=False)  
        # Calculate the soft labels with temperature scaling  
        y_teacher_soft = tf.nn.softmax(y_teacher / temperature)  
        y_pred_soft = tf.nn.softmax(y_pred / temperature)  
        # Calculate the losses  
        loss = alpha * cce(y_true, y_pred) + (1 - alpha) * tf.reduce_mean(  
            tf.reduce_sum(y_teacher_soft * tf.math.log(y_teacher_soft / y_pred_soft), axis=1))  
    grads = tape.gradient(loss, student.trainable_variables)  
    optimizer.apply_gradients(zip(grads, student.trainable_variables))  
    return loss  
  
# Training the student model  
batch_size = 32  
epochs = 20  
for epoch in range(epochs):  
    for i in range(0, len(X_train), batch_size):  
        batch_x = X_train[i:i+batch_size]  
        batch_y = y_train[i:i+batch_size]  
        loss = train_step(batch_x, batch_y)  
    print(f"Epoch {epoch+1}, Loss: {loss.numpy()}")  
  
# Evaluate the student model  
student_preds = student.predict(X_test)  
student_accuracy = accuracy_score(np.argmax(y_test, axis=1), np.argmax(student_preds, axis=1))  
print(f"Student Model Accuracy: {student_accuracy}")  
  
# Plotting the results  
plt.figure(figsize=(8, 4))  
plt.bar(['Teacher', 'Student'], [teacher.evaluate(X_test, y_test, verbose=0)[1], student_accuracy], color=['blue', 'green'])  
plt.xlabel('Model')  
plt.ylabel('Accuracy')  
plt.title('Comparison of Teacher and Student Model Accuracies')  
plt.show()  
```

```
I0000 00:00:1726910775.680384    3240 device_compiler.h:188] Compiled cluster using XLA!  This line is logged at most once for the lifetime of the process.
Epoch 1, Loss: 1.1607104539871216
Epoch 2, Loss: 0.9736051559448242
Epoch 3, Loss: 0.8129515051841736
Epoch 4, Loss: 0.6794897317886353
Epoch 5, Loss: 0.5709139108657837
Epoch 6, Loss: 0.48844414949417114
Epoch 7, Loss: 0.4272041916847229
Epoch 8, Loss: 0.38004907965660095
Epoch 9, Loss: 0.34442684054374695
Epoch 10, Loss: 0.31542283296585083
Epoch 11, Loss: 0.2903161346912384
Epoch 12, Loss: 0.26882752776145935
Epoch 13, Loss: 0.2505309581756592
Epoch 14, Loss: 0.2343800663948059
Epoch 15, Loss: 0.21960528194904327
Epoch 16, Loss: 0.20574475824832916
Epoch 17, Loss: 0.19352231919765472
Epoch 18, Loss: 0.18223638832569122
Epoch 19, Loss: 0.172018900513649
Epoch 20, Loss: 0.16305921971797943
7/7 ━━━━━━━━━━━━━━━━━━━━ 0s 37ms/step
Student Model Accuracy: 0.78
```

最终结果：

![](images/wx-d38731bc6e88.webp)
