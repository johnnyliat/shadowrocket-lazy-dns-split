# 补集变化报告

由 compile_supplement.py 每日编译生成，请勿手动编辑。
内容为本次构建的事实记录：条数、相对上一版的增减、实质丢失、手动规则重叠检查。
上一版指构建前 rules/ 下已提交的补集文件。

## 条数

| 补集 | 条数 |
|---|---:|
| SupplementA（直连补集） | 69 |
| SupplementP（代理补集） | 85 |
| SupplementAd（去广告补充） | 15 |

## 相对上一版

### SupplementA
变化：+0 / -1
删掉：
- DOMAIN-SUFFIX,aihot.virxact.com

### SupplementP
变化：+0 / -0
无变化。

### SupplementAd
变化：+0 / -0
无变化。

## 实质丢失（A 层被减条目中失去直连覆盖的）

- DOMAIN-SUFFIX,aihot.virxact.com

## 手动规则重叠检查

逐条对照上游判定（直连表 / 代理表 / 去广告表 / 上游本地规则），不含手动规则自身。

合计 49 条：冗余 3 条、与上游相反 45 条、上游无收录 1 条。

| 手动规则 | 类型 | 结论 | 说明 |
|---|---|---|---|
| `DOMAIN-SUFFIX,hsbc,DIRECT` | 后缀 | 上游无收录 | 只有手动规则在管 |
| `DOMAIN-SUFFIX,hsbc-alternatives.de,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc-transactionservices.de,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc-zertifikate.de,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.ae,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.am,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.bm,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.ca,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.co.id,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.co.in,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.co.jp,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.co.kr,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.co.mu,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.co.nz,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.co.th,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.co.uk,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.com,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.com.ar,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.com.au,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.com.bd,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.com.bh,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.com.br,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.com.cn,DIRECT` | 后缀 | 冗余 | 上游直连已覆盖 |
| `DOMAIN-SUFFIX,hsbc.com.eg,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.com.hk,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.com.mo,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.com.mt,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.com.mx,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.com.my,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.com.ph,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.com.sg,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.com.tr,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.com.tw,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.com.uy,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.com.vn,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.de,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.fr,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.lk,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.net,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbc.uk,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbcamanah.com.my,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbcinnovationbanking.com,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbcinsurance.com.cn,DIRECT` | 后缀 | 冗余 | 上游直连已覆盖 |
| `DOMAIN-SUFFIX,hsbcnet.com,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbcprivatebank.com,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,hsbcqh.com.cn,DIRECT` | 后缀 | 冗余 | 上游直连已覆盖 |
| `DOMAIN-SUFFIX,hsbctrinkaus.de,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
| `DOMAIN-SUFFIX,ip.cn,PROXY` | 后缀 | 与上游相反 | 上游走直连，手动翻为PROXY |
| `DOMAIN-SUFFIX,vv1865.com,DIRECT` | 后缀 | 与上游相反 | 上游走代理，手动翻为DIRECT |
