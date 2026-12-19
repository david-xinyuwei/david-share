# train_one.py: one process (one GPU) learns to steer
import torch

# One frame from each of 4 clips: 4 pixels, the pixel under the lane centre is 1
frames = torch.tensor([[1., 0., 0., 0.],
                       [0., 1., 0., 0.],
                       [0., 0., 1., 0.],
                       [0., 0., 0., 1.]])
# The driver's steering angle for each frame, in degrees; negative is left
steer = torch.tensor([[-20.], [-10.], [10.], [20.]])

model = torch.nn.Linear(4, 1, bias=False)  # angle = pixels times weights, summed
torch.nn.init.zeros_(model.weight)         # the 4 weights start at 0
opt = torch.optim.SGD(model.parameters(), lr=1.0)


def flat(v):                               # print 4 numbers on one line
    return [round(n, 4) for n in v.flatten().tolist()]


for step in range(1, 31):
    loss = ((model(frames) - steer) ** 2).mean()  # how far from the driver
    opt.zero_grad()
    loss.backward()                        # gradient: which way each weight should move
    if step == 1:
        print(f"gradient at step 1 {flat(model.weight.grad)}")
    opt.step()                             # move the weights against the gradient
    if step in (1, 2, 3, 30):
        print(f"weights after step {step} {flat(model.weight)}")
