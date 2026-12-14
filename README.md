# ads2027-headless-sim

**Author:** Zhenhang Zhang, School of Aeronautics and Astronautics, Zhejiang University  
Email: 22624043@zju.edu.cn · ORCID: [0009-0003-8667-0485](https://orcid.org/0009-0003-8667-0485)

Headless Keysight ADS 2027 circuit simulation from Python, packaged as an agent skill (Claude Code `SKILL.md` format) and usable as a plain Python toolkit.

- Build schematics from a Python parts list, with a per-pin netlist check
- Edit parameters in place, run S-parameter / harmonic balance / parameter sweeps
- Read datasets into pandas; Pout / drain efficiency / PAE / gain for PA testbenches
- Touchstone (S1P–S4P) blocks; N-port S-parameter testbench CLI
- Layout generated from the same route as the schematic, with a pin-coincidence check
- License vendor-daemon check and repair
- A pitfall list collected while building PA / Doherty / LMBA optimisation testbenches

## Requirements
- Windows, Keysight ADS 2027 with a valid license (the scripts use its bundled Python 3.14 and the official `keysight.ads` API)
- System Python 3 for the launcher (`run_ads.py`) and any optimiser / post-processing
- `examples/ex_hb_pa.py` additionally needs a transistor model library in your workspace (default: Wolfspeed CGH40 design kit as library `CGH40_r6`; set `ADSK_PA_DEVICE=lib:cell` for another 4-pin FET)

## Install
As a Claude Code skill:
```
git clone https://github.com/Talyorpan/ads2027-headless-sim ~/.claude/skills/ads2027-headless-sim
```
Then configure the workspace:
```
copy scripts\adsk_config.example.json scripts\adsk_config.json
```
and edit `ADS_WS` (workspace folder) and `ADS_LIB` (a library in it). Environment variables with the same names override the file. `ADS_HOME` is auto-detected under `<drive>:\Program Files\Keysight\ADS2027`.

## Quick start
```
python scripts/check_license.py
python scripts/run_ads.py scripts/probe_cell.py ads_tlines:MLIN
python scripts/run_ads.py scripts/sparam_tb.py --cell ads_behavioral:Hybrid90 --n 4 --f 1 3 0.5
python scripts/run_ads.py scripts/examples/ex_layout_route.py
```
Then read `SKILL.md` and `references/pitfalls.md`.

Scripts create scratch cells named `adsk_*` and rebuild them from scratch each time; do not point them at cells you edit by hand.

## Citation
If this toolkit helps your work, please cite it (GitHub "Cite this repository" button, or `CITATION.cff`):
> Zhenhang Zhang, *ads2027-headless-sim: headless Keysight ADS 2027 circuit simulation from Python*, 2026. https://github.com/Talyorpan/ads2027-headless-sim

## License
MIT, Copyright (c) 2026 Zhenhang Zhang. ADS, keysight.ads and device models are products of their respective owners and are not included.

---

## 中文说明

作者：Zhenhang Zhang（浙江大学航空航天学院），邮箱 22624043@zju.edu.cn，ORCID [0009-0003-8667-0485](https://orcid.org/0009-0003-8667-0485)。

用 Python 无头调用 Keysight ADS 2027 做电路仿真，可作为 agent skill（Claude Code 的 `SKILL.md` 格式）使用，也可以当普通 Python 工具包用。

功能：用元件表搭原理图并逐脚核对网表、原地改参数、跑 S 参数 / 谐波平衡 / 扫参、读 dataset、算 PA 的 Pout / 效率 / PAE / 增益、接 Touchstone 文件、按同一份路由生成与原理图一致的版图并核对引脚、许可证守护进程自检自修，另附实测踩坑清单。

使用前提：Windows + 有许可证的 ADS 2027。`examples/ex_hb_pa.py` 还需要工作区里有晶体管模型库（默认 Wolfspeed CGH40 设计套件，库名 `CGH40_r6`）。

安装：克隆到 `~/.claude/skills/ads2027-headless-sim`，把 `scripts/adsk_config.example.json` 复制成 `adsk_config.json`，填写工作区路径 `ADS_WS` 和库名 `ADS_LIB`。ADS 安装目录会自动查找。

脚本会新建并反复重建名为 `adsk_*` 的草稿 cell，不要指向你手工编辑的 cell。遇到 "ADS license not available" 先运行 `python scripts/check_license.py`。
