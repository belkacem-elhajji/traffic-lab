import unittest
import torch
from research.phase49 import agent as a
from research.phase42.pilot import seconds
from research.train import weights


class Hybrid(unittest.TestCase):
    def test_pressure_boundaries(self):
        x = torch.zeros(81,32)
        x[:,16] = torch.arange(-40,41)/120
        expected = [seconds(k/3)//5 for k in range(-40,41)]
        self.assertEqual(a.graded().online(x).argmax(-1).tolist(),expected)
        torch.testing.assert_close(a.prior(x).sum(-1),torch.zeros(81))

    def test_residual(self):
        x = torch.zeros(32)
        agent = a.Agent(23)
        b = a.old.Agent(23)
        self.assertEqual(weights(agent),weights(b))
        torch.testing.assert_close(agent.online(x),b.online(x)+a.prior(x))
        torch.testing.assert_close(agent.target(x),agent.online(x))
        with torch.no_grad():
            agent.online.adv.bias[3] += 10
        self.assertEqual(agent.online(x).argmax().item(),3)
        self.assertEqual(a.preferred(x).item(),1)

    def test_reward_and_bootstrap(self):
        self.assertEqual(a.Policy.arm,"B")
        v = torch.zeros(2,32)
        v[0,16] = -1
        q = a.prior(v)
        target = a.old.target(torch.ones(2),torch.tensor([.9,0]),q,-q)
        torch.testing.assert_close(target,torch.tensor([1-.9*.15,1.]))
