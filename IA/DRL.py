import os
import random
from PIL import Image as pil
import torch
from torchvision import transforms
from collections import deque
import pygame
import matplotlib.pyplot as plt
import numpy as np
pygame.init()
print("DRL.py -> 1 from py")

imgFolder = "dist/screenshot"

transform = transforms.Compose([
    transforms.Resize((56, 86)),
    transforms.ToTensor(),
    transforms.Normalize((0.5,), (0.5,))
])

def ImgToTensor(folder):
    img_list = []
    for file in os.listdir(folder):
        filePath = os.path.join(folder, file)
        try:
            img = pil.open(filePath).convert("RGB")
            img_tensor = transform(img)
            img_list.append(img_tensor)
        except Exception as e:
            print(f"Erreur lecture {filePath} : {e}")

    return img_list

dataSet = ImgToTensor(imgFolder)

print(f"Nombre d'images chargee : {len(dataSet)}")
print(f"Taille image : {dataSet[0].shape}")

actions = ["wait","click"]
lastReward = None


class DQNAgent:
    def __init__(self):
        super().__init__()
        self.actionDim = len(actions)
        self.LR = 1e-4  # learning rate
        self.gamma = 0.99
        self.epsilon = 1.0
        self.epsilonDecay = 0.995
        self.epsilonMin = 0.1
        self.memorySize = 5000
        self.batchSize = 32

        # --- Réseau ---
        self.model = self.buildModel()
        self.optimizer = torch.optim.Adam(self.model.parameters(), lr=self.LR)
        self.Loss = torch.nn.MSELoss()

        # --- Mémoire ---
        self.memory = deque(maxlen=self.memorySize)

    # def buildModel(self):
    #     return torch.nn.Sequential(
    #         torch.nn.Conv2d(3, 16, 3, stride=2),
    #         torch.nn.ReLU(),
    #         torch.nn.Conv2d(16, 32, 3, stride=2),
    #         torch.nn.ReLU(),
    #         torch.nn.Flatten(),
    #         torch.nn.Linear(32*12*20, 128),
    #         torch.nn.ReLU(),
    #         torch.nn.Linear(128, self.actionDim)
    #     )

    def buildModel(self):
        conv = torch.nn.Sequential(
            torch.nn.Conv2d(3, 16, 3, stride=2),
            torch.nn.ReLU(),
            torch.nn.Conv2d(16, 32, 3, stride=2),
            torch.nn.ReLU(),
            torch.nn.Flatten()
        )

        with torch.no_grad():
            sample = torch.zeros(1, 3, 56, 86)
            n_flatten = conv(sample).shape[1]

        return torch.nn.Sequential(
            *conv,
            torch.nn.Linear(n_flatten, 128),
            torch.nn.ReLU(),
            torch.nn.Linear(128, self.actionDim)
        )

    def selectAction(self, state):
        if random.random() < self.epsilon:
            return random.randint(0, self.actionDim - 1)
        with torch.no_grad():
            state = state.unsqueeze(0)
            QValue = self.model(state)
            return torch.argmax(QValue).item()

    def store_transition(self, state, action, reward, next_state, done):
        self.memory.append((state, action, reward, next_state, done))


    def doAction (self,action):
        with open("action.txt", "w") as file:
            if action == "wait":
                file.write("wait")
            elif action == "click":
                file.write("click")

    # def getReward(self):
    #     try:
    #         with open("reward.txt", "r") as file:
    #             value = file.read().strip()
    #             return float(value)
    #     except FileNotFoundError as e:
    #         print(f"fichier 'reward.txt' non trouvé:\n{e}")
    #         return 0.0

    # def getReward(self):
    #     global lastReward
    #     try:
    #         with open("reward.txt", "r") as file:
    #             value = float(file.read().strip())
    #             if value != lastReward:
    #                 lastReward = value
    #                 return value
    #             else:
    #                 return 0.0
    #     except FileNotFoundError:
    #         return 0.0

    def getReward(self):
        try:
            with open("reward.txt", "r")  as file:
                value = float(file.read().strip())
            return value
        except FileNotFoundError:
            return 0.0
        except ValueError as e:
            print(f"Erreur conversion reward.txt : {e}")
            return 0.0

    def trainSet(self):
        if len(self.memory) < self.batchSize:
            return

        batch = random.sample(self.memory, self.batchSize)
        states, actions, rewards, next_states, dones = zip(*batch)

        states = torch.stack(states)
        next_states = torch.stack(next_states)
        actions = torch.tensor(actions)
        rewards = torch.tensor(rewards, dtype=torch.float32)
        dones = torch.tensor(dones, dtype=torch.float32)

        # Q(s,a)
        q_values = self.model(states)
        q_values = q_values.gather(1, actions.unsqueeze(1)).squeeze(1)

        # Q_target = r + gamma * max(Q(next_state))
        with torch.no_grad():
            q_next = self.model(next_states).max(1)[0]
            q_target = rewards + self.gamma * q_next * (1 - dones)

        # Loss + backprop
        loss = self.Loss(q_values, q_target)
        self.optimizer.zero_grad()
        loss.backward()
        self.optimizer.step()

        self.epsilon = max(self.epsilonMin, self.epsilon * self.epsilonDecay)


plt.style.use("dark_background")

rewards_history = []
epsilons_history = []

model = DQNAgent()

i = 0
while True:
    state = dataSet[i]
    nextState = state
    done = False

    actionIndex = model.selectAction(state)
    action = actions[actionIndex]
    model.doAction(action)

    reward = model.getReward()
    done = (reward == -1)
    model.store_transition(state, actionIndex, reward, nextState, done)
    model.trainSet()

    if i % 10 == 0:
        print(f"[Step {i}] epsilon = {model.epsilon:.4f}, reward = {reward}")

    rewards_history.append(reward)
    epsilons_history.append(model.epsilon)


    # if i % 200 == 0 :
    #     fig, ax1 = plt.subplots(figsize=(10, 5))
    #     ax1.set_ylim([-1, 5])
    #     ax1.set_title("Évolution du modèle (100 steps)", fontsize=14, color="white")
    #     ax1.set_xlabel("Steps", color="white")
    #     ax1.set_ylabel("Reward", color="cyan")
    #
    #     line1, = ax1.plot(rewards_history, label="Reward", color="cyan", linewidth=1, alpha=0.6)
    #
    #     window = 10
    #     if len(rewards_history) >= window:
    #         moving_avg = np.convolve(rewards_history, np.ones(window) / window, mode='valid')
    #         line3, = ax1.plot(range(window - 1, len(rewards_history)), moving_avg,
    #                           label="brain", color="#46F527", linewidth=2)
    #
    #     ax2 = ax1.twinx()
    #     ax2.set_ylabel("Epsilon", color="orange")
    #     line2, = ax2.plot(epsilons_history, label="Epsilon", color="orange", linestyle="--")
    #
    #     ax1.grid(True, linestyle="--", alpha=0.5)
    #     fig.tight_layout()
    #     lines = [line1, line2]
    #     if len(rewards_history) >= window:
    #         lines.append(line3)
    #     labels = [line.get_label() for line in lines]
    #     ax1.legend(lines, labels, loc="upper left", fontsize=10, facecolor="black", edgecolor="white")
    #
    #     if len(rewards_history) >= window:
    #         if moving_avg[-1] > moving_avg[0]:  # tendance positive
    #             ax1.text(len(rewards_history) // 2, 4.5, "Le modèle apprend !",
    #                      fontsize=12, color="lime", ha="center")
    #         else:
    #             ax1.text(len(rewards_history) // 2, 4.5, "⚠️ Pas d'amélioration",
    #                      fontsize=12, color="red", ha="center")
    #
    #     plt.show()

    i += 1
    if i >= len(dataSet):
        i = 0
        print (f"Recomensont depuis le debut\tDRL.py i -> {i}")
