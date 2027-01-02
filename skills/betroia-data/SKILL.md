---
name: betroia-data
description: 查询 Betroia(290102) 的会员/渠道/设备/IP、充提钱包与每日余额、注单游戏与结算、活动奖励扭蛋、会员日报、数据中心报表与后台操作记录。
---
# 调用方式（异步，两步）
1. POST <接口地址>
   - 请求头：Content-Type: application/json，另带一个浏览器 User-Agent（不带会被 Cloudflare 拦截）
   - body 里放参数，所有参数都是字符串（写成数字会返回 HTTP 400）
   - 返回 {"run_id": ..., "status": "pending"}
   - HTTP 400：参数不对，problems 里写明是哪一个
2. 每 2～3 秒 GET <接口地址>/runs/<run_id>，直到 status 不再是 pending / running
   - status=success：结果在 output.data，格式 {columns, rows, row_count, truncated}，rows 的每一行是「列名: 值」
   - status=error：error 里只写出错的环节，不写原因。先把 limit 调小再查（单次结果超过约 200 KB 会出错）；仍出错再检查参数
   - HTTP 404：地址错了或接口已停用
   - HTTP 429：超过每分钟 60 次
   - dataset 写错时 status 仍是 success，rows 里只有一行 {error, available（可用的数据集）}
3. 必须用能发 POST 的方式调用，比如 curl、Python requests/httpx。

接口地址（凭地址即可调用，请勿外泄；本仓库是公开的，真实地址不提交，见下面「地址配置」）：
- A 会员渠道设备：<A 接口地址>
- B 充提钱包：<B 接口地址>
- C 投注游戏：<C 接口地址>
- D 活动奖励：<D 接口地址>
- E 日报报表：<E 接口地址>

地址配置（真实地址只放本机，不进仓库）：
- 方式一：环境变量 BETROIA_HOOK_A … BETROIA_HOOK_E
- 方式二：复制 endpoints.example.json 为 endpoints.local.json（已在 .gitignore 里）并填入真实地址
- 自用的 .skill 包可以直接把真实地址写在上面五行里；这样的文件不要提交

# 实测备注（2026-12-18 实测后更新；与文档不一致的地方以实测为准，再变时更新这里）
- 早期文档写过另一个控制台域名和 state=done / outcome / outputs.data 的返回格式，都已作废；本文件上面的写法是实测正确的。
- output.data 里除了文档列的字段，还有 notes、rows_read、elapsed_ms。run_id 是 32 位十六进制字符串。数值字段是数字类型，ID 类多为字符串。
- user_ids 参数最长 256 个字符，超了返回 HTTP 422 BAD_INPUTS。一次最多带约 25 个会员 ID，多了要分批。
- limit=5000 会出错。activity_config 的 config_json 只返回前 3000 字，分总代页签的活动配置从接口看不全，以后台页面为准。
- 响应头不带 charset，正文是 UTF-8；Windows PowerShell 5.1 要自己按 UTF-8 解码，否则中文乱码。
- 云端机房 IP（如 Claude 云端会话）会被 Cloudflare 直接拦截（403「Attention Required」），带浏览器 User-Agent 也不行；办公/家用网络的电脑上正常。云端调不通时，给用户一个在本机跑的取数脚本（Windows 用 .cmd 包 PowerShell，可断点续跑），把结果打包成 zip 带回来再分析。
- 浏览器里的网页（包括对话里渲染的页面）调不了：接口没有跨域响应头。
- status=error 不一定是参数或 limit 的问题。2026-12-14 曾出现 reward_records、bonus_detail、wallet_transactions、activity_risk 只取 5 行、查老日期也出错，同一时间其他数据集正常。遇到这种情况先用 5 行的小查询分别试新老日期，确认是数据集本身出错后带 run_id 找接口方，不要反复重跑大批量取数。
- 用过的取数方式：
  - 首充会员名单：B 接口 first_recharge 按天取。订单上的 pay_app_type / pay_os_type 是客户端上报值，可被伪装；和同一会员的登录系统（login_detail 的 os_type）对不上时要警惕。
  - 首充活动彩金：D 接口 reward_records 加 a_types=13；钱包账变里的类型代码是 opt_code=12（首次充值活动）。
  - 同设备关联：D 接口 activity_risk 的 same_device_user_ids；标签 10000999 同设备风控用户、10000011 无优惠（风控）。
  - 同 IP：A 接口 same_ip_accounts 按天取（每页 20～40 行，user_ids 列很长）；user_profile 的 register_ip_hash 可直接按注册 IP 聚合。
  - 留存按首充口径自算：E 接口 user_daily 按会员分批取，与 retention_report 核对一致。
  - 单个游戏的表现：E 接口 game_report 按天取（每页 500 行可用，一天约 2,400 款游戏），用「占全站投注人数的比例」排除大盘波动；C 接口 user_bet_summary 加 game_ids 按天取，可分新老玩家。games 里同名游戏有多个厂商版本，先按 game_id 确认是哪一款。
  - 首页排序 / 推荐改动时间：E 接口 admin_logs 加 keyword=Game，能看到 SaveGameSort 的编辑时间，看不到改了什么；game_recommend_config 只有当前配置，没有历史。
- 2026-12-18 实测（23 个小查询全部成功，12-14 出错的 reward_records、activity_risk 已恢复）：
  - 文档没列、实际返回的字段：
    - user_profile：reg_cli_type、status、is_pay
    - login_detail：cli_type、app_pack_no、is_first_login、is_login_by_token、phone_brand（多为空）
    - recharge_orders / first_recharge：login_os_type、login_device_hash（下单时的登录系统和设备，可直接和 pay_os_type 比对，不用再关联 login_detail）、general_no、pay_type、point_type、vip_level、before_pay_count、add_money_status
    - withdraw_orders：usd_rate、put_type、put_type_group_name、app_type、os_type、vip_level
    - bet_histories：bonus_hit、flow、refund_bonus、game_class、general_no、user_type
    - activity_risk：a_type、same_ip_user_ids、reward_cfg
    - reward_records：reward_name、wallet_type、receivable_time、dama_multiple、source、vip_level
    - sport_orders：bonus_bet、refund_reason、maker_id
    - admin_logs：log_id、operator_id
  - 日期格式不统一：E 组的 stat_day / day_time 是 20261217（整数），A、B、C 组是 2026-12-17。合并前先统一。
  - output.data.notes 会写明哪些字段按脱敏规定不提供、哪些是带密钥的编号；编号是「第 1 版密钥」，换版后对不上。
  - 核对结果：
    - withdraw_orders.account_hash 是 32 位大写，usd_amount = point ÷ usd_rate，和文档一致
    - login_terminal_summary 各端 pay_amount 合计比 platform_report 少 0.05%；各端 active_users 相加比全盘口多约 8%（一人多端），和文档一致
    - bet_histories_balance：balance_after = balance_before − bet + hit，逐笔对得上
    - daily_balance：前一天收盘 + 当天变动 = 当天收盘，对得上
    - bonus_detail 的 opt_code 是整数；opt_code 12 的 give_amount = platform_report.first_recharge_bonus；bonus_detail 合计 = give_cash_amount，platform_report.give_amount = give_cash_amount + commission_amount
    - retention_report 观察日是今天的格子是半截数（12-16 批次的 d3 在 12-18 只算到 04:00），和文档一致
    - sport_orders 1 天范围内能区分 settled_won / settled_lost / refunded / unsettled
  - code_dict 有 app_type（19 种）、cli_type、os_type、kyc_status、login_act_type、user_type、recharge/withdraw 状态等，取值以它为准。
- 已实测可用：上面列的全部数据集，加上 vip_changes、login_results、daily_balance、sport_orders、jackpot_rewards、bet_histories_balance、login_terminal_summary、fission_report、withdraw_orders 的 account_hash。

# 辅助脚本（可选）
`scripts/betroia.py` 把「POST → 轮询 → 429 重试 → 翻页」包成一条命令，已带浏览器 User-Agent，也认早期文档的 state/outcome/outputs 格式。接口代号 A–E。地址按顺序找：环境变量 BETROIA_HOOK_A…E → 同目录的 endpoints.local.json → 本文件的地址行：

    python scripts/betroia.py A register_summary start_date=2026-12-01 end_date=2026-12-09 generals=4
    python scripts/betroia.py B recharge_orders start_date=2026-12-09 filter_codes=2 --all --csv out.csv
    python scripts/betroia.py E --run <run_id>        # 只查已有 run_id

默认输出结果 JSON；limit 必填，没传时脚本自动带 limit=200（admin_logs、activity_config 自动用 50）；`--all` 自动按 limit/offset 翻完所有页；`--csv` 存成文件。接口地址等同凭证：不要写进回复、报告、commit 或公开仓库，指代时说「A 接口」「E 接口」。

# 通用约定
- dataset、limit 必填。
- 日期：start_date / end_date 用 YYYY-MM-DD，指盘口本地日（UTC-6）。不填默认今天；end_date 不填等于 start_date。
- 多个值用英文逗号分隔。
- 分页：limit 是每页行数（必填），offset 是跳过的行数。row_count 等于 limit 时说明还有下一页。
- 单次返回上限约 200 KB：
  - 明细类数据集 limit 用 200；admin_logs、activity_config 用 50
  - 汇总类数据集可以用 1000；按渠道（dims 含 pack）查多天时用 200
  - 只要统计数时，优先用汇总类数据集
- 时间都已换成盘口本地时间。
- 金额已除以精度 10000，单位是本币 MXN（currency 字段）。
- 哈希值都是原值的 MD5（32 位小写），各数据集通用、可以互相关联：
  - device_hash：设备号
  - ip_hash / register_ip_hash / login_ip_hash：IP
  - mac_hash：登录日志里的 mac（和 device_hash 不是同一个来源）
  - 例外：withdraw_orders 的 account_hash 不是 MD5，见 B 组的说明
- 默认排除测试/内部账号（user_type≥100）；传了 user_ids 时不排除。
- 账变、注单数据量大：请带 user_ids，日期范围不要超过 1～3 天。

# A 会员渠道设备
可选参数：user_ids, device_hashes, ip_hashes, pack_nos, generals

- user_profile：会员基础信息。传 user_ids 按会员查，否则按注册日期查。
  - 归属：general、pack_no、pid
  - 类型：user_type（2 手机注册、6 邮箱注册）、is_test_account
  - 注册：reg_time、os_type、reg_app_type、device_hash、register_ip_hash
  - 最近登录：login_time、last_os_type、last_app_type
  - VIP：vip_level（当前等级）
  - KYC：kyc_status、kyc_status_name
  - 手机/邮箱：phone_/email_ 开头的 bound、verified、bind_time、verify_time、verified_at_bind
    - verify_time 是近似值：取账号最后一次更新时间
  - 其他：labels
- register_summary：按「总代 × 注册方式」汇总。
  - 字段：reg_users（注册人数）、reg_verified（已验证）、reg_verified_at_register（注册时就验证）、other_method_verified（另一种方式已验证）、reg_verified_ratio（已验证占比）
- same_ip_accounts：同一 IP 下的账号。
  - 字段：ip_source（register 按注册 IP / login 按登录 IP）、ip_hash、accounts（账号数）、user_ids（最多列 200 个）、first_seen、last_seen
  - 只传日期：列出这段时间内账号数 ≥2 的 IP，按账号数从多到少
  - 传 user_ids 或 ip_hashes：反查这些会员/IP 关联的全部账号。注册 IP 查全部历史，登录 IP 只查所选日期内
- vip_changes：VIP 等级变化。
  - 字段：change_time、old_level、new_level、direction（up 升级 / down 降级 / same 等级没变）、pay_sum_at_change、bet_sum_at_change
  - 传 user_ids 时查全部历史
- login_results：登录和注册行为。
  - 字段：action_name（登录方式）、result（success/fail）、fail_reason、app_type、os_type、ip_hash、mac_hash
- login_detail：登录明细。
  - 字段：login_time、app_type、os_type、device_hash、login_ip_hash、pack_no、device_model、os_version、app_version、user_agent、国家/地区/城市
  - device_model、os_version：库里有值就用库里的，否则从 user_agent 解析。iPhone 没有机型；部分安卓浏览器会隐藏机型
  - app_version 字段是空的（客户端没有往这个字段上报）；客户端版本号 client_version 不提供：它只存在登录附加信息里，那个字段按脱敏规定不提供，user_agent 里也解析不出来
  - 可用 ip_hashes 过滤
- device_history：「会员 × 设备」汇总。传 device_hashes 查一个设备关联过哪些会员，传 user_ids 查一个会员用过哪些设备。
- user_labels：标签变更流水。
- user_labels_asof：结束日当天 24:00 时会员拥有的标签。必须传 user_ids，start_date、end_date 都要传。
- label_dict：标签代码与名称对照。
- channels：渠道、总代、媒体、包体类型。
- attribution：广告归因（媒体来源、广告系列、广告组、点击 ID、extra 里的素材信息）。
- code_dict：代码对照，包括 os/app/cli/user_type、KYC、登录行为、充提状态、体育结算状态等。
- opt_code_dict：账变类型与名称对照。

# B 充提钱包
可选参数：user_ids, order_nos, pack_nos, filter_codes（订单按 status 过滤，账变按 opt_code 过滤）

- recharge_orders：充值订单，按 stat_time（itime）取数。
  - status：2 是成功，其余见 code_dict
  - 同一笔订单可能返回多行（每个状态一行）；求和前先按 status 过滤
  - 报表口径的充值额 = status=2 且 pay_type≠4 的 real_point 之和
- first_recharge：首笔成功充值订单，含发起时的终端和设备。
- withdraw_orders：提现订单，按 stat_time 取数。
  - 报表口径的提现额 = status=3 的 point 之和
  - usd_amount = point ÷ usd_rate。用的是盘口当前配置的汇率，不是下单当天的汇率
  - account_hash：收款账户（会员填的提现账户）的编号，32 位大写十六进制，账户为空时是空字符串
    - 同一个账户永远是同一个编号，可以分组、去重，用来查多个会员提到同一个收款账户
    - 它不是 MD5：按脱敏规定用带密钥的算法算出，不能还原，拿真实账户号算 MD5 对不上，也不能和 device_hash、ip_hash 比对
    - 系统换密钥后新旧编号对不上，跨期比对前先确认
- wallet_transactions：钱包账变，含变动前后的现金和奖励余额。
- user_balance：当前余额。
- daily_balance：每人每天收盘余额。
  - 字段：stat_day、cash_close_balance、bonus_close_balance、cash_change_in_day、bonus_change_in_day
  - 日期最多 31 天（超过时只返回最早的 31 天，不报错）；请带 user_ids 或 pack_nos
  - 算法：当前余额倒推（减去之后每小时的账变汇总）。汇总表约有 1 小时延迟，当天和前一天的值可能有小误差

# C 投注游戏
可选参数：user_ids, game_ids, maker_ids, pack_nos

- bet_histories：注单明细。
  - 字段含义：bet 含彩金；hit 返奖，含本金；win = hit − bet + refund_amount；code 有效投注；is_refund、refund_amount 退款
  - 电子和真人注单在结算后才写入，所以都是已结算的单
  - round_id：绝大多数厂商（含 PP、Playtech、PatePlay、PopOK）的 round_id 就是注单号 bill_no，不能用来把同一局的多笔注单归并；实测只有 Red Tiger_EVO、Spribe 是真实局号
- bet_histories_balance：注单明细加下注前后的钱包余额。列和 bet_histories 相同，最后多 balance_before、balance_after。不需要余额时用 bet_histories（更快，日期不限 3 天）。
  - balance_before：这笔注单扣款前的余额；balance_after：这笔注单最后一条账变（有返奖时是返奖）之后的余额
  - 是钱包本金余额，不含彩金；取自钱包账变，与 B 组 wallet_transactions 的 cash_before / cash_after 一致
  - 日期范围最多 3 天（含首尾），超过时只返回一行 {error}；请带 user_ids
  - 找不到对应账变时两列是 null：扣款比注单记录早 1 小时以上的注单会这样，体育注单约一半是 null，其余注单极少
  - 押注方向 / 玩法明细按脱敏规定不提供
- sport_orders：体育注单，按下注时间取数。
  - settle_status：settled_won（已结算赢）、settled_lost（已结算输）、refunded（退款或取消）、unsettled（未结算）
  - 日期跨度超过 7 天时，无法区分输和未结算，统一返回 lost_or_unsettled
  - 其他字段：bet_time、settle_time、bet、win_payout（派彩）、refund_amount
- jackpot_rewards：大奖类账变，opt_code 包括 10015 Jackpot 活动奖励、19 扭蛋大奖、307 外接奖池返奖。厂商游戏内的奖池中奖混在 hit 里，分不出来。
- user_bet_summary：按会员汇总投注和返奖。
- bet_win_ratio：每日赢钱玩家比例。
- games / makers：游戏、厂商的当前资料。
- game_recommend_config：首页推荐配置。

# D 活动奖励
可选参数：user_ids, activity_ids, a_types

- reward_records：奖励发放与领取。
- activity_risk：活动风控拦截记录。
- promo_items / promo_item_use：道具实例与使用记录。
- activity_config / activity_config_history：活动当前配置与留存的历史版本。
- gacha_points / gacha_draws / gacha_rewards：扭蛋次数流水、抽卡记录、奖励记录。

# E 日报报表
可选参数：user_ids, generals, pack_nos, dims（day / general / pack）, keyword, operator

- user_daily：「统计日 × 会员」日报，同时可当作每日活跃明细（是否登录/充值/投注及次数，充提、投注、返奖、有效投注、赠送、佣金、公司输赢、奖励领取）。
  - vip_level：会员当前的 VIP 等级（查历史日期返回的也是现在的等级，不是当天的；要当天的等级用 A 组 vip_changes）
  - is_agent：是否代理号，1 是 0 否。口径同后台会员列表：现在有下级会员就是 1，与统计日当天有没有下级无关
- platform_report：平台报表，含 active_users（当天登录过的会员去重数）。dims=general/pack 时就是渠道报表。
  - first_recharge_bonus：首充赠送，是总赠送 give_amount 的一部分。只算账变类型 12「首次充值活动」；新人礼包、存款优惠道具、VIP 每日首充等不在内
  - 按总代或渠道拆开后相加，与按天的数可能差 0.01（各行分别取两位小数）
- login_terminal_summary：「统计日 × 登录端」汇总。要各端的日活、充值时用它，不要全量翻 login_detail。
  - 字段：stat_day、app_type、app_type_name、active_users（当天在这个端登录过的会员去重数）、pay_users（充值人数）、pay_amount（充值额）、currency
  - 充值按订单发起时的端归属，口径是 status=2 且 pay_type≠4 的 real_point
  - 一个会员当天用了两个端，两个端各算一次：各端人数相加会大于全盘口去重人数，全盘口的数用 platform_report
  - 各端 pay_amount 之和与 platform_report 的充值额可能有极小差异（实测一天差约 0.05%）：这里从订单表现算，platform_report 读的是汇总表
  - 可用参数：start_date、end_date、limit、offset
  - app_type_name 显示为「其他N」的是编码表里还没有名称的端
- fission_report：裂变报表，每天一行。口径同后台「代理活动统计」页。
  - 代理：new_agent_users（当天成为代理的人数）、active_agent_users（当天有人通过他注册的上级人数）
  - 裂变注册：fission_register_users（当天注册且有上级的人数）= new_agent_fission_users（上级也是当天注册）+ old_agent_fission_users
  - 裂变会员（有上级的会员）当天的：fission_pay_users / fission_pay_amount（充值）、fission_first_pay_users / fission_first_pay_amount（首充）、fission_put_users / fission_put_amount（提现）、fission_bet_users / fission_bet_amount（投注）、fission_hit_amount（返奖）、fission_user_net_win（会员输赢 = 返奖 − 投注）
  - 佣金（赠送）：commission_users、commission_amount，以及 invite_ / bet_ / pay_ / vip_ / team_commission_amount
    - 统计的是当天所有领佣金的人，不只是被邀请的人
    - team_commission_amount 已包含在 invite_commission_amount 里，各类佣金不要直接相加，总数看 commission_amount
  - 与其他数据集不同的地方（照后台页面的算法）：注册类只排除体验金临时号，充值、投注类不排除测试账号；当天没有裂变注册的日子没有这一行
  - 可用参数：start_date、end_date、pack_nos、generals（换成名下全部渠道再筛；传了 pack_nos 时只按 pack_nos）、limit、offset；只能按日，dims 不起作用
- game_report / maker_report：游戏报表、厂商报表。
- bonus_detail / bonus_summary：彩金明细、彩金汇总。
- retention_report：留存报表。
  - 日期是批次日，不是观察日：ret_ / repay_ / rebet_ 开头的三组按首充日分批，regpay_ 开头的按注册日分批
  - N 日留存看的是批次日之后第 N−1 天（d2 是次日）。要「观察日 = 昨天」的次日留存，取批次日 = 前天的 d2
  - 出数时间：后台每天盘口本地 04:00 左右重算最近 30 天。某个观察日的数在它结束后的 04:30（本地）之后才完整，请在这之后拉
  - 观察日是今天的格子只统计到当天 04:00，是半截数，之后还会变大；观察日还没到的格子是 0
- admin_logs：后台操作记录（谁在什么时间改了什么）。
  - 字段：op_time、operator、opt_type（新增/编辑/删除/财务/审核…）、func（功能）、route、target_id、detail、old_value（改动内容与改前数据：按脱敏规定只返回 32 位编号，看不到原文）、op_option（操作说明）
  - keyword 在功能名、内容、路由、操作类型里模糊匹配，例如 Activity、Pack、Label、编辑；operator 按操作人账号精确匹配
  - 后台登录记录不返回；涉及密码的记录，内容显示为 [已隐藏]

# 已知限制
- 客户端版本号（client_version）不提供：只存在按脱敏规定不提供的字段里；app_version 一直是空的。iPhone 没有机型；部分安卓浏览器会隐藏机型。
- 厂商游戏内的奖池中奖无法单独拆出。
- 多数厂商的真实局号库里没有（round_id 存的是注单号）；押注方向 / 玩法明细按脱敏规定不提供。
- 登录失败只记录了封号、重复注册等原因，没有密码错误。
- 提现折美元用的是当前汇率（盘口汇率历史表里全是 0，没法用当天汇率）。
- 「赔率」若在厂商侧调整，后台操作记录里查不到。