# Third-party material in this folder

`runs/2026-12-19_kda_decode_h100/results/fla_fused_recurrent.py` is `fla/ops/kda/fused_recurrent.py` of [flash-linear-attention](https://github.com/fla-org/flash-linear-attention) at commit `c93edc20718d70a677a0cdc855115173e1fc8f3b`, as installed on the test VM. The first message of stage 2 (`runs/2026-12-19_kda_decode_h100/stage2/messages.json`) contains the same file, the stage-2 kernels (`stage2/r01.py` to `stage2/r06.py`) were written by the model starting from it, and `results/cache_baseline/` holds the Triton compiler output of its kernel. They are used under the MIT License of flash-linear-attention, copied here from that commit:

```text
MIT License

Copyright (c) 2023-2026 Songlin Yang, Yu Zhang, Zhiyuan Li

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
