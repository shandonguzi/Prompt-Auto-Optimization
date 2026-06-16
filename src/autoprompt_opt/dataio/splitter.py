import random
from typing import Sequence

from autoprompt_opt.dataio.schema import DataRow


def split_dataset(
    data: Sequence[DataRow],
    train_ratio: float = 0.8,
    valid_ratio: float = 0.1,
    seed: int = 42,
) -> tuple[list[DataRow], list[DataRow], list[DataRow]]:
    rng = random.Random(seed)
    idx = list(range(len(data)))
    rng.shuffle(idx)
    n_train = int(len(data) * train_ratio)
    n_valid = int(len(data) * valid_ratio)
    train = [data[i] for i in idx[:n_train]]
    valid = [data[i] for i in idx[n_train : n_train + n_valid]]
    test = [data[i] for i in idx[n_train + n_valid :]]
    return train, valid, test
