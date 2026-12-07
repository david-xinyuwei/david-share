# VAD: Putting **Vectorized Scene Representation** to Work in Multi-Sensor 3D Perception

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../../README.MD) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **Author**: Xinyu Wei (魏新宇) — Microsoft AI Lead Senior System Engineer

**English** | [中文](README-CN.md)

Vectorized Scene Representation for Efficient Autonomous Driving

Over the past five years, 3D perception for autonomous driving has gone through two turning points:

1. From **single sensors** (camera only or LiDAR only) to **multi-sensor fusion**;
2. From **static, frame-by-frame** processing to **temporal memory**.




## 1. Core Ideas of the Three Schools

### The Vision School (the Tesla Vision Story)

Before 2016, vision played a supporting role in autonomous driving: recognizing traffic lights and lane lines was enough.
After 2017, YOLOv3 and FPN reached 60 FPS on edge devices, and the vision camp began to claim that "cameras beat lasers".
In April 2021, Tesla removed the millimeter-wave radar from the Model 3 & Y and introduced **"pure-vision BEV"**:

1. In every frame, the images from 8 cameras go through a CNN/Transformer for feature extraction;
2. Monocular depth estimation projects the pixels onto the bird's-eye-view plane (BEV);
3. A Transformer infers 3D boxes, semantic grids and velocity vectors on the BEV in a single pass;

As a result, perception, planning and even part of prediction all happen on the BEV plane, and the whole software stack gets **one unified coordinate system and high information density**.
Pure vision, however, suffers noticeably at night, in rain and fog, and from depth degradation at long range; no matter how strong the depth network is, it cannot fill in a scene "out of thin air" when no photons come back from it.

### The LiDAR School ("I Only Trust Millimeter-Level Depth")

Strictly speaking, LiDAR stands for Light Detection And Ranging. It measures the distance to a target with laser light (the optical band), so a more accurate Chinese name would be one meaning "laser ranging / laser detection".

In the Chinese industry, however, LiDAR is usually called "laser radar". The "radar" here does not mean conventional **RADAR** (Radio Detection And Ranging, which uses radio waves); it is an established name that stresses that LiDAR belongs to the same family of **active ranging** sensors as "millimeter-wave radar" and "ultrasonic radar".

| Sensor | Full English name           | Operating band                           | Common Chinese names                        |
| ------ | --------------------------- | ------------------------ | -------------------- |
| RADAR  | Radio Detection And Ranging | Radio (millimeter wave, centimeter wave) | "millimeter-wave radar", "automotive radar" |
| LiDAR  | Light Detection And Ranging | Laser (near infrared, visible light)     | "laser radar", "laser rangefinder"          |

![images](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/UniAD/VAD-Training/images/1.png)

Therefore:

- LiDAR ≠ radar in the traditional sense (electromagnetic waves); it uses laser beams;
- In autonomous driving and robotics, the name "laser radar" is widely accepted, but in substance it is still Light Detection And Ranging.

Both are "active ranging" sensors: they emit a signal, receive its reflection and compute the distance from the round-trip time. The difference is that **RADAR emits radio waves, while LiDAR emits laser pulses**.

### "How Does a Beam of Light Become a 3D Coordinate?"

1. **Emit a pulse**
   The internal laser (usually in the eye-safe 1550 nm band) emits an extremely short pulse, nanoseconds wide.

2. **The light flies out and comes back**
   The pulse scatters off the surface of an obstacle, and a tiny fraction of its photons reaches the sensor.

3. **Timing**
   An electronic clock measures the "emit → receive" time Δt; the speed of light is c≈3×10⁸ m/s;
   distance d = (c × Δt) / 2. We divide by 2 because the light travels the path twice, out and back.

4. **Scanning**
   To capture the whole scene, LiDAR has to keep changing the pulse direction. There are two mainstream approaches:

   - **Mechanical rotation**: the laser emitter and optics rotate together as one assembly (the classic Velodyne "bucket").
   - **MEMS/phased array**: the housing stays fixed, and micro-mirrors or an optical phased array swing the beam direction rapidly.

5. **Measure the angles in sync**
   The rotating part contains an encoder that records the current horizontal angle θ and vertical angle φ.
   This gives the 3D coordinates:

   ```
   x = d · cosφ · cosθ
   y = d · cosφ · sinθ
   z = d · sinφ
   ```

   

   Each pulse yields one (x,y,z,reflectance) point; the tens of thousands of points in one frame make up a **point cloud**.

   ![images](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/UniAD/VAD-Training/images/2.png)

### Why Autonomous Driving Likes LiDAR

- **High depth accuracy**: errors at the 2 cm level, independent of lighting.
- **Controllable density**: 32-beam, 64-beam, 128-beam... the more beams, the denser the point cloud.
- **Intuitive rays**: it provides 3D geometry directly, which makes it easier for downstream algorithms to estimate volumes and trajectories.
- **Drawbacks**: expensive; its effective range shrinks in rain, snow and dense fog; almost blind to color and texture.
  Adding cameras therefore lets the system "see both accurately and clearly".



Waymo's first-generation driverless car carried a 64-beam HDL64 LiDAR and later a 128-beam "petal" unit; a single LiDAR unit once cost as much as 7.5 × 10⁴ US dollars.
LiDAR models fall roughly into three categories:

- **PointNet/PointPillars**: stack the four-dimensional x,y,z,r features directly into pillars;
- **VoxelNet / SECOND**: voxelization at 0.1–0.2 m, with 3D convolutions extracting local semantics;
- **SparseConv**: sub-manifold convolution, with sparse hash tables for a significant speedup.

On 3D detection metrics, LiDAR alone still outperforms pure vision of the same size;
but without color, texture and context, it is weak at recognizing traffic signs and work zones.

![images](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/UniAD/VAD-Training/images/3.png)

### The Fusion School (Represented by VAD)

The fusion school's goal is to "use the camera's strengths to make up for the laser's weaknesses". It comes in three levels:

| Fusion stage | Representative      | Description                                                         |
| -------- | ------------------- | --------------------------------------- |
| Pixel level  | UVTR                | Project LiDAR depth onto every pixel, then concatenate the features |
| BEV level    | BEVFusion / **VAD** | Each sensor produces its own BEV, then concat / Deformable Attn     |
| Box level    | MV3D                | Two detection pipelines → box-level fusion → NMS                    |

VAD uses **BEV-level fusion + temporal ConvGRU**, and at the end a **Vectorization Head** converts the dense grid or detection-box data into **polyline vectors** that can be used directly for planning decisions.

Concretely, VAD's key advantages fall into two levels:

------

## ⚙️ I. Fusion Level (Integrating Sensor Data)

VAD fuses information from both "multiple cameras" and "LiDAR":

- **Camera data**: depth estimation and view transformation build a top-down (BEV) feature map that carries rich color and texture information as well as semantic details such as lane lines;
- **LiDAR data**: the ranging point cloud is accurate and reliable (it records object distances and contours with centimeter-level precision); after voxelization or SparseConv processing, its information is embedded into the same BEV grid.

Next, **Deformable Cross-Attention** matches the two precisely on the BEV plane (geometric alignment). As a result, the system gets:

- ✅ dense semantic features that are accurate both near and far;
- ✅ a stable, reliable representation of spatial geometry.

------

## 📌 II. Planning Level (From Dense Grids to Vectorized Representations)

The fused dense grid is detailed, but it is large and hard to use efficiently, so VAD then **vectorizes** the data into polylines:

- Static road data (map) → road-boundary polylines and lane-line polylines;
- Predictions for the surrounding dynamic vehicles → polylines of their future paths;
- The ego vehicle's planned trajectory → a polyline of the ego vehicle's future path;

It also sets up three explicit **safety constraints**:

- Collision avoidance (keep enough distance from other vehicles)
- Boundary keeping (the car stays within the safe lane boundaries)
- Direction consistency (the direction of motion stays consistent with the lanes and the road structure)

This vectorization brings clear advantages:

- ✅ data size shrinks from dense grids of tens of MB to polylines of a few tens of KB;
- ✅ inference becomes much faster (2~9×);
- ✅ the output is explicit and easy to understand: every polyline maps clearly to the real world (easy to interpret, debug and maintain).

**One point deserves special emphasis**:

Vectorization does **not go directly** from camera images or LiDAR point clouds to polylines. The data is first fused into a fine-grained BEV grid, and only then expressed as polylines or trajectories of concrete instances. This two-step strategy keeps the result accurate, clear, efficient and easy to use.

------

## 📐 What VAD Vectorizes, with Examples

| Vectorized element                                       | Data source                             | Why vectorize                                                                              | Example (polyline form)                                         |
| ------------------------------- | ---------------------- | ------------------------------------------ | -------------------------------------------------- |
| ① Static road geometry                                   | BEV grid + Map Query                    | The raw grid is huge and unwieldy, and lanes need a clear instance-level representation    | `[(-10,0),(0,0),(10,0)]` represents one lane line               |
| ② Future trajectories of surrounding dynamic vehicles    | BEV grid + Agent Query                  | A polyline shows clearly and directly "where the vehicle will go in the next 3 seconds"    | One trajectory as 6 predicted points: `[(2,5),(4,7),(6,9)...] ` |
| ③ Planned trajectory of the ego vehicle                  | Planning Transformer                    | Polylines are easy for the controller to track and to check distance constraints against   | Ego trajectory with 6 waypoints: `[(0,0),(1,0),(2,0)...]`       |
| ④ Safety-constraint boundary regions (collision/boundary) | Relationships among the polylines above | The polyline format makes "distance or angle constraints" fast to compute                  | Lateral safety margin 1.5 m, longitudinal safety distance 3 m   |

------

## ✨ Data Size Before and After Vectorization (At a Glance)

| Data form                     | Representation                                                                                                                                   | Data size (memory)          | Interpretability  | Efficiency and speed |
| ----------------- | ------------------------------------------------------------ | -------------------- | -------- | ------------- |
| Conventional dense grid       | BEV feature (256×200×200 float), etc.                                                                                                            | tens of MB                  | Hard to interpret | Slower               |
| ✅ **After VAD vectorization** | ① Map vectors (100 lines × 20 points × 2 coordinates)<br>② Motion Vectors (15 vehicles × 6 points × 2 float)<br>③ Ego Vector (6 points × 2 float) | <25 KB (heavily compressed) | Easy to interpret | 2–9× faster          |

**A complete, concrete data example**:

```
Map Vectors     100条×20点×2坐标点(float)
Motion Vectors  15辆车×6点×2坐标点(float)
Ego Vector      自车轨迹6点×2坐标点(float)
```



------

## 📋 In One Sentence (VAD's Core Idea)

VAD's real innovation is not simply stacking data the old way; it is a clear, effective two-stage process:

```
摄像头多视角图像 + LiDAR点云
        ↓ 融合为BEV精确栅格表示（密集栅格形式）
        ↓ 进一步精简为折线“向量表示”
           • 道路轮廓
           • 动态车辆轨迹
           • 自车运动规划轨迹
        ↓ 使用规划器直接规划，并施加显式的3条安全约束（防碰撞、防越界、方向约束）
```



------

## 🚩 Summary: VAD's Core Innovation and Value

VAD's real "vectorization" does not process raw images or LiDAR points directly. Instead, it goes:

From the fused BEV grid features ❌ → to clear, explicit polylines ✔️ (representing roads, traffic participants and the ego trajectory), and then uses these explicit, compact polylines to guide the autonomous vehicle's subsequent path planning and safety-constraint computation.

This explicitness and efficiency are VAD's most significant, fundamental innovation over conventional dense BEV grid methods, and the root cause of its gains in efficiency and performance.

## VAD Overall Workflow

![images](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/UniAD/VAD-Training/images/5.png)

1. **Left: perception backbone**
   - Multi-view camera images first enter the BEV Encoder (ResNet+Lift-Splat, explained earlier).
   - It outputs one fused BEV feature map (the yellow grid).
2. **Middle: Vectorized Scene Learning**
   - **Map Queries** (small pink squares) are fed to the *Vectorized Map Transformer*, which distills HD-map elements such as lane lines and curbs into polyline *Map Vectors*.
   - **Agent Queries** (small blue squares) go into the *Vectorized Motion Transformer*, which produces multimodal polyline *Motion Vectors* for the surrounding vehicles over the next 3 seconds.
   - Both branches "write back" their features into the queries (*Updated Map/Agent Query* in the figure), so the planner downstream can use them directly.
3. **Right: Planning Transformer (inference stage)**
   - The **Ego Query** (green) acts as the "representative of the ego vehicle". It reads the Keys/Values of both *Agent* and *Map* (k,v in the figure) to perceive the environment and finally decodes the *Ego Vector*: a polyline of 6 waypoints covering the ego vehicle's next 3 seconds.
   - Driver intent enters as a high-level text command (for example "Turn Left"); **Ego Status** information such as real-time speed and steering-wheel angle can also be passed to the planner.
4. **Far right: Vectorized Planning Constraints (active only during training)**
   - Three rules (detailed in the next figure) act directly on the polylines during training and replace hand-written heuristics.

**Timeline**: perception + scene vectorization take about 50 ms; the planning Transformer needs only 3 ms to output the Ego Vector.

## Three Vector-Level Safety Constraints

![images](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/UniAD/VAD-Training/images/5.png)

1. **Ego-Agent Collision Constraint**
   - The yellow arrows mark two safety lines: lateral and longitudinal.
   - When the distance between the ego (blue) polyline and the red car's polyline falls below the threshold, the loss grows linearly and forces the network to adjust the planned points.
2. **Ego-Boundary Overstepping Constraint**
   - If the ego polyline comes < 1 m from the physical lane boundary, it is penalized immediately, which pushes the trajectory inward.
   - This way, even when the map grid is sparse, the "tires scraping the curb" problem does not occur.
3. **Ego-Lane Directional Constraint**
   - The nearest lane centerline (yellow arrow) serves as the heading reference.
   - If the overall direction of the ego polyline is > 10° off from it, an angle penalty is added to prevent driving against traffic or weaving in an S-shape.

All three constraints are "instance-level", differentiable and need no post-processing. This is the biggest payoff of VAD planning's insistence on vectorization.



## Real Driving Footage & Polyline Output

![images](https://github.com/xinyuwei-david/david-share/blob/master/Deep-Learning/UniAD/VAD-Training/images/6.png)

Each row shows **six raw camera views + a BEV polyline plot**, so you can match "what the car sees" with "what VAD outputs".

### Row 1: Driving Straight Through an Intersection

- BEV

   

  In the plot on the right:

  - The red/orange/yellow Motion polylines show the displacement of different vehicles over 0 – 3 seconds; the lighter the color, the closer to the current moment.
  - The green Plan polyline is the ego trajectory, which goes straight through the intersection.

### Row 2: Turning Left onto a Main Road

- The thick blue polyline first moves into the center of the intersection and then turns left, following the road geometry perfectly.
- The thin gray lines in the BEV plot are the vectorized lane boundaries; the Planning polyline keeps a reasonable lane width from them.

### Row 3: Yielding to Pedestrians

- In the front view, two pedestrians have just stepped onto the crosswalk.
- In the BEV, pedestrians are drawn as short yellow arrows; the Planner shifts the ego trajectory slightly to the right and slows down (the front part of the curve bends into an S shape), so that the collision distance satisfies rule 2-1 in the figure above.

The whole process needs no dense grids or hand-written rules: **"see → predict → avoid" is connected end to end**, and the polyline plots let engineers see at a glance whether the plan is too tight or the heading is off.

------

### Summary

- **Figure 1** gives an overview of the VAD pipeline: camera + LiDAR → BEV features → vectorization → planning.
- **Figure 2** shows how training uses 3 intuitive, differentiable safety rules to "constrain" the polyline output, so the model learns that hitting other cars, crossing lane lines and driving against traffic are all penalized.
- **Figure 3** shows how the model does on real streets: clean polylines, sensible maneuvers, and output a person can read.

------

## 2 Technical Terms Quick Reference

### 2.1 Sensors and Data Forms

| Term        | Full name                                   | Plain explanation                                                                                                                                                                                             |
| ------------------ | --------------------------------------- | ------------------------------------------------------------ |
| Camera      | Camera                                      | Like a phone camera, it outputs 2D color images (arrays of RGB pixels).                                                                                                                                       |
| LiDAR       | Light Detection And Ranging ("laser radar") | Scans the environment with a fast-rotating laser beam and measures how long the light takes to fly out and bounce back, which gives the **true distance** to object surfaces. Its output is usually a frame of tens of thousands of XYZ points. |
| Point cloud | ——                                          | The raw output of LiDAR. Think of it as a 3D scatter plot: one point = (x, y, z, reflectance).                                                                                                               |
| BEV         | Bird-Eye-View                               | Projects the 3D world onto a flat top-down view, as if a drone were looking straight down. Convenient for 2D convolutions and planning algorithms.                                                             |
| Voxel       | Volumetric Pixel                            | The 3D version of a pixel. Space is cut into small cubes that store LiDAR points or features.                                                                                                                 |

### 2.2 Neural Network Modules

| Module                     | Full name / composition      | In plain words                                                                                                                                       |
| -------------------------- | ---------------------------- | ------------------------------------------------------------ |
| CNN                        | Convolutional Neural Network | A convolutional network, good at data such as pixel grids, where neighboring elements are highly correlated.                                          |
| ResNet-50                  | Residual Network, 50 layers  | A classic CNN whose "residual connections" let even 50 layers train stably. VAD uses it as the image feature extractor.                               |
| SparseConv                 | Sparse Convolution           | "Convolve only the voxels that contain points": it skips empty voxels and speeds up 3D convolution significantly.                                     |
| Transformer Self-Attention | ——                           | Every position "talks" to every other position in the same input, which captures long-range dependencies. VAD's BEV Encoder can optionally use it.     |
| Deformable Attention       | "Deformable attention"       | Instead of always looking at the center of a fixed grid, it learns "where to look" to extract the most relevant information. VAD uses it to align the camera BEV with the LiDAR BEV. |
| GRU                        | Gated Recurrent Unit         | A recurrent network lighter than LSTM that uses gates to remember time series.                                                                        |
| ConvGRU                    | Convolutional GRU            | Replaces the fully connected layers in a GRU with convolutions, which suits spatial data such as images/BEV better. VAD uses it to remember the past 4 BEV frames. |

### 2.3 Evaluation Metrics

| Abbreviation | Meaning                    | How to read it                                                                                    |
| ----- | -------------------------- | ----------------------------------------------------------- |
| mAP          | mean Average Precision     | The more accurate the detection boxes, the higher the mAP (0–100%).                               |
| NDS          | NuScenes Detection Score   | The official nuScenes composite score, covering position, size and orientation. A score of ≈56 is decent. |
| IoU3D        | 3D Intersection-over-Union | Overlap volume of a 3D box and the ground truth / their union volume. 1 means a perfect overlap.  |

------

## 3 How LiDAR Works

1. **Emit**
   The laser (1550 nm, eye-safe) emits nanosecond-scale pulses.

2. **Fly**
   The light hits an object and is reflected; a few photons return to the detector.

3. **Time**
   Δt·c/2 = distance d; c = 3×10⁸ m/s, and the division by 2 accounts for the round trip.

4. **Scan**

   - Mechanical rotation: the Velodyne bucket.
   - MEMS/phased array: solid-state scanning mirrors or optical phased arrays.

5. **Add the angles**
   Read θ and φ from the encoder, then convert with trigonometry

   ```
   x = d·cosφ·cosθ
   y = d·cosφ·sinθ
   z = d·sinφ
   ```

   

   The result is one frame of point cloud.

**Why LiDAR is popular**

- Error <2 cm;
- Unaffected by night or tunnels;
- Gives 3D geometry directly;
- Drawbacks: expensive, attenuated by rain and fog, no color.

## 4 From Pixels to 3D: Two Complete Examples

### 4.1 Example 1: A Sedan Merging from the Right (Single Static Frame)

**Given**

- Pixel (u,v) = (920, 500)
- Camera intrinsics fx = fy = 820, cx = 800, cy = 450
- The depth network predicts a depth of d = 20 m for this pixel
- Camera mounting offset (0, 0, 1.5 m)

**Steps**

1. Back-project to camera coordinates:

   ```
   X_cam = (u - cx) * d / fx = 2.9 m
   Y_cam = (v - cy) * d / fy = 1.2 m
   Z_cam = d = 20 m
   ```

   

2. Transform to vehicle-body coordinates with the extrinsics:

   ```
   X_car = 2.9,  Y_car = 1.2,  Z_car = 18.5
   ```

   

3. With a BEV grid resolution of 0.2 m:

   ```
   i = round(X/0.2)=15,  j = round(Z/0.2)=92
   ```

   

4. Synchronize the LiDAR. If the point cloud contains (2.95, 1.1, 18.4), it also lands in (15, 92).
   Image and LiDAR features can now be fused with weights in the same BEV cell.

### 4.2 Example 2: A Pedestrian Occluded for 4 Consecutive Frames (Temporal)

Frames t−3 to t: the car passes a bus that hides the pedestrian → the pedestrian is visible only in the first frame.
ConvGRU folds the historical BEVs (H_{t−3} … H_{t−1}) into the memory H_t and interpolates a longitudinal speed of 1.5 m/s.
When the current frame has almost no pedestrian pixels or points, H_t can still output a predicted box, which keeps the Planner from accelerating straight into the pedestrian.

------

## 5 The Ten Learnable Submodules: Structure and Tensor Shapes

The table below gives the input/output shape of each layer (B=batch, N_cam=6, C=256, H=W=200).

| #    | Module                 | Input → Output                                                         | Main layers / Notes                         |
| ---- | ---------------------- | ------------------------------------------------------------ | ------------------------------------------- |
| 1    | ResNet-50              | 6×3×900×1600 → multi-scale {C3 1/8, C4 1/16, C5 1/32}                  | conv1-5; 23 M parameters                    |
| 2    | FPN / 1×1              | the multi-scale maps above → 6×C×H×W (1/8)                             | lateral 1×1 + upsampling                    |
| 3    | DepthHead              | C×H×W → 1×H×W (continuous) or 80×H×W (discrete bins)                   | 3×3 Conv + ReLU + Up                        |
| 4    | SparseConv Enc         | sparse point-cloud tensor → C×H×W                                      | SubMConv3D×3 + ResBlk; voxel 0.1 m          |
| 5    | X-Attn                 | Img-BEV + LiDAR-BEV → Fused                                            | Deformable Attn, offset×8                   |
| 6    | BEV Encoder            | Fused → C×H×W                                                          | 6×(Conv 3×3 + BN + ReLU)                    |
| 7    | ConvGRU                | {H_{t-k}…H_t} → H'_t                                                   | gated 3×3 convolution, memory of 4 frames   |
| 8    | 3D Det Head            | H'_t → Heatmap 10× + Box 8×                                            | Center-based                                |
| 9    | BEV Seg Head           | H'_t → Seg 10×                                                         | 3×3 Conv×4                                  |
| 10   | **Vectorization Head** | H'_t + Query → Map Vector Nm×Np×2, Agent Motion Na×Tf×2, Ego Traj Tf×2 | Map/Agent/Ego Query + Two-stage Transformer |

Example tensor shapes (B=1):

- Img-BEV shape = (6, 256, 200, 200)
- LiDAR-BEV shape = (256, 200, 200)
- Fused-BEV shape = (256, 200, 200)
- Map Query shape = (100, 256)
- Map Vector output (100, 20, 2)

------

### 5.1 Vectorization Head: Detailed Flow

1. **Map Query → BEV features**
   - Deformable Attn(Q_map, K=fused BEV, V=fused BEV)
   - An MLP regresses the output point coordinates into 20 polyline vertices.
2. **Agent Query**
   - Initial query length 300; attention over the BEV yields its features;
   - The Motion Decoder predicts 3 multimodal trajectories, each with Tf=6 (3 s).
3. **Ego Query + interaction**
   - EgoQuery interacts with the Agent/Map Queries in two layers → rich environmental semantics.
   - PlanningHead: MLP(fc512-fc256-fc12) → 6 future coordinates.
4. **Three planning constraints**
   - Collision: if the ego-agent distance is < 1.5 m (lateral) & 3 m (longitudinal) → linear penalty.
   - Boundary: distance to the drivable boundary < 1 m → linear penalty.
   - Direction: angle between the ego vector and the nearest lane vector >20° → angle penalty.

------

### 5.2 Loss Functions and Hyperparameters

| Loss                      | λ           | Notes                                                |
| ------------------------- | ----------- | -------------- |
| L_map (Manhattan + Focal) | 1.0         | vectorized map                                       |
| L_motion (l1 + Focal)     | 1.0         | Agent Motion                                         |
| L_imi (Imitation)         | 1.0         | Ego vs GT                                            |
| L_col (collision)         | 5.0         | uses the smaller of the lateral and longitudinal distances |
| L_bd (boundary)           | 5.0         | δ_bd=1 m                                             |
| L_dir (direction)         | 2.0         | δ_dir=2 m                                            |
| L_total                   | Σ λ_i · L_i |                                                      |

Optimizer AdamW(lr 2e-4, wd 0.01); Cosine Annealing over 60 epochs; warm-up 1 000 iter.

------

## 6 Datasets and Annotation Differences

### 6.1 nuScenes Core Fields

```
{
  "translation": [35.4, -18.2, 1.01],   // xyz (m)
  "size": [4.21, 1.82, 1.55],           // l w h
  "rotation": [0.01, 0.00, 0.31, 0.95], // quat w x y z
  "velocity": [0.5, 0.1, 0],
  "name": "car",
  "attribute_name": "vehicle.moving"
}
```



- yaw: when converting quaternion → Euler angles, mind the rotation order;
- The Z origin is 0.73 m below the axle; add 0.73 to get a ground height of 0.

### 6.2 Lyft-Level5 Conversion

Script snippet:

```
def lyft2nusc(box_lyft):
    # lyft yaw 0° 指 x-forward，nusc yaw 0° 指 y-forward
    swap = rot_z(pi/2)
    center = box_lyft[:3]
    size = box_lyft[3:6]
    quat = swap.multiply(Quaternion(box_lyft[6:10]))
    return nusc_box(center, size, quat)
```



### 6.3 Waymo & KITTI Differences at a Glance

| Dataset | yaw 0° direction | z origin | Frame rate | Recommendation                                            |
| ----- | ----------- | ------ | ----- | ------------------------ |
| KITTI   | z-forward        | roof     | 10 Hz      | rotate by +1.57 rad; offset z                             |
| Waymo   | x-forward        | ground   | 20 Hz      | slightly different from nuScenes, easy to make compatible |



### Refer to:

*https://arxiv.org/pdf/2303.12077*