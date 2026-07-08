import torch
print('CUDA Available:', torch.cuda.is_available())
print('Device count:', torch.cuda.device_count() if torch.cuda.is_available() else 0)
