-- =====================================================================
-- 云账 · 小企业 AI 记账系统 —— 数据库结构 (PostgreSQL 13+)
-- 设计要点：
--   1) 多租户隔离：所有业务表带 tenant_id
--   2) 财务金额精确：统一 NUMERIC(14,2)，禁用 float
--   3) Agent 友好：数电票/卡片 payload 用 JSONB
--   4) 账证表三层：原始凭证 -> 会计凭证 -> 账簿/报表
-- 建表顺序已按外键依赖排列，可直接执行。
-- =====================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- =====================================================================
-- 一、组织与权限
-- =====================================================================

-- 租户（企业）
CREATE TABLE tenants (
  id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name               VARCHAR(100) NOT NULL,                 -- 企业名称
  unified_credit_code VARCHAR(18) UNIQUE,                   -- 统一社会信用代码
  tax_type           VARCHAR(20) NOT NULL DEFAULT 'small',  -- small 小规模 / general 一般纳税人
  industry           VARCHAR(50),                           -- 所属行业（影响科目与税率）
  plan               VARCHAR(20) NOT NULL DEFAULT 'free',   -- free / pro（免费增值）
  status             VARCHAR(20) NOT NULL DEFAULT 'active', -- active / suspended / closed
  created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 用户（老板/会计/员工）
CREATE TABLE users (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id  UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  name       VARCHAR(50) NOT NULL,
  phone      VARCHAR(20),
  role       VARCHAR(20) NOT NULL DEFAULT 'owner',  -- owner 老板 / accountant 会计 / employee 员工
  status     VARCHAR(20) NOT NULL DEFAULT 'active',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- =====================================================================
-- 二、基础财务（科目 + 会计期间 + 会计凭证）
-- =====================================================================

-- 会计科目（预置财政部标准科目，可自定义）
CREATE TABLE accounts (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id  UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  code       VARCHAR(20) NOT NULL,                     -- 科目编码，如 1002 / 6602
  name       VARCHAR(50) NOT NULL,                     -- 科目名称，如 银行存款 / 管理费用
  category   VARCHAR(20) NOT NULL,                     -- asset / liability / equity / cost / pnl
  direction  VARCHAR(10) NOT NULL DEFAULT 'debit',     -- debit 借 / credit 贷（余额方向）
  parent_id  UUID REFERENCES accounts(id),             -- 层级
  is_system  BOOLEAN NOT NULL DEFAULT false,           -- 是否系统预置（不可删）
  is_active  BOOLEAN NOT NULL DEFAULT true,
  UNIQUE (tenant_id, code)
);

-- 会计期间（月结/封账）
CREATE TABLE accounting_periods (
  id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  period    CHAR(7) NOT NULL,                           -- YYYY-MM
  status    VARCHAR(20) NOT NULL DEFAULT 'open',        -- open / closing / closed
  closed_at TIMESTAMPTZ,
  UNIQUE (tenant_id, period)
);

-- 会计凭证（记账凭证头）
CREATE TABLE vouchers (
  id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id    UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  voucher_no   VARCHAR(30) NOT NULL,                     -- 凭证字号，如 记-2026-001
  period       CHAR(7) NOT NULL,                         -- 会计期间 YYYY-MM
  voucher_date DATE NOT NULL,
  summary      VARCHAR(200),                             -- 摘要
  source_type  VARCHAR(20) NOT NULL DEFAULT 'manual',    -- auto AI自动 / manual 手工 / import 导入
  source_ref   JSONB,                                    -- 生成依据（原始凭证/流水/agent任务）
  confidence   NUMERIC(5,2),                             -- AI 置信度 0-100
  preparer     UUID REFERENCES users(id),                -- 制单人
  status       VARCHAR(20) NOT NULL DEFAULT 'draft',     -- draft / pending / confirmed / audited / posted
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, period, voucher_no)
);

-- 会计凭证分录（明细）
CREATE TABLE voucher_entries (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  voucher_id UUID NOT NULL REFERENCES vouchers(id) ON DELETE CASCADE,
  account_id UUID NOT NULL REFERENCES accounts(id),
  direction  VARCHAR(10) NOT NULL,                       -- debit 借 / credit 贷
  amount     NUMERIC(14,2) NOT NULL,
  summary    VARCHAR(200),
  aux        JSONB,                                      -- 辅助核算 {employee_id, counterparty_id, project}
  line_no    INT NOT NULL DEFAULT 1
);

-- =====================================================================
-- 三、资金（银行流水）
-- =====================================================================

-- 银行账户
CREATE TABLE bank_accounts (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id  UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  name       VARCHAR(50) NOT NULL,                     -- 如 招商银行基本户
  account_no VARCHAR(30),
  currency   VARCHAR(10) NOT NULL DEFAULT 'CNY',
  is_active  BOOLEAN NOT NULL DEFAULT true
);

-- 银行流水（日记账数据源）
CREATE TABLE bank_transactions (
  id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id        UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  bank_account_id  UUID REFERENCES bank_accounts(id),
  trans_date       DATE NOT NULL,
  direction        VARCHAR(10) NOT NULL,                -- income 收 / expense 支
  amount           NUMERIC(14,2) NOT NULL,
  balance          NUMERIC(14,2),                       -- 交易后余额
  counterparty     VARCHAR(100),                        -- 对方户名
  summary          VARCHAR(200),                        -- 摘要
  category_hint    VARCHAR(50),                         -- AI 分类提示
  matched_voucher_id UUID REFERENCES vouchers(id),      -- 匹配到的会计凭证
  status           VARCHAR(20) NOT NULL DEFAULT 'pending', -- pending / matched / posted
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- =====================================================================
-- 四、往来款（应收应付 / 账龄催收）
-- =====================================================================

-- 往来单位（客户/供应商/员工/其他）
CREATE TABLE counterparties (
  id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  name      VARCHAR(100) NOT NULL,
  type      VARCHAR(20) NOT NULL DEFAULT 'customer',    -- customer / supplier / employee / other
  contact   VARCHAR(50),
  phone     VARCHAR(20),
  UNIQUE (tenant_id, name)
);

-- 应收应付明细（账龄与催收基础）
CREATE TABLE receivable_items (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  counterparty_id UUID NOT NULL REFERENCES counterparties(id),
  direction       VARCHAR(10) NOT NULL,                 -- receivable 应收 / payable 应付
  amount          NUMERIC(14,2) NOT NULL,               -- 原始金额
  balance         NUMERIC(14,2) NOT NULL,               -- 未结余额（催收按此）
  due_date        DATE NOT NULL,                        -- 到期日
  status          VARCHAR(20) NOT NULL DEFAULT 'open',  -- open / near / overdue / settled
  voucher_id      UUID REFERENCES vouchers(id),
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- =====================================================================
-- 五、员工与薪酬
-- =====================================================================

-- 员工
CREATE TABLE employees (
  id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id          UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  name               VARCHAR(50) NOT NULL,
  id_no              VARCHAR(18),
  position           VARCHAR(50),
  salary_base        NUMERIC(14,2),                     -- 基本工资
  social_ins_base    NUMERIC(14,2),                     -- 社保基数
  provident_base     NUMERIC(14,2),                     -- 公积金基数
  special_deductions JSONB,                             -- 专项附加扣除 {child_edu:2000, elder:3000,...}
  status             VARCHAR(20) NOT NULL DEFAULT 'active', -- active / resigned
  created_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 工资表（逐月逐人，累计预扣个税）
CREATE TABLE payrolls (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id           UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  employee_id         UUID NOT NULL REFERENCES employees(id),
  period              CHAR(7) NOT NULL,                 -- YYYY-MM
  gross_salary        NUMERIC(14,2) NOT NULL DEFAULT 0, -- 应发
  social_ins_company  NUMERIC(14,2) DEFAULT 0,          -- 社保（公司）
  social_ins_personal NUMERIC(14,2) DEFAULT 0,          -- 社保（个人）
  provident_company   NUMERIC(14,2) DEFAULT 0,          -- 公积金（公司）
  provident_personal  NUMERIC(14,2) DEFAULT 0,          -- 公积金（个人）
  cumulative_income   NUMERIC(14,2) DEFAULT 0,          -- 累计收入（预扣法）
  cumulative_deduct   NUMERIC(14,2) DEFAULT 0,          -- 累计扣除
  tax                 NUMERIC(14,2) NOT NULL DEFAULT 0, -- 本期应预扣个税
  net_salary          NUMERIC(14,2) NOT NULL DEFAULT 0, -- 实发
  voucher_id          UUID REFERENCES vouchers(id),     -- 对应发放凭证
  status              VARCHAR(20) NOT NULL DEFAULT 'draft', -- draft / paid
  UNIQUE (tenant_id, employee_id, period)
);

-- =====================================================================
-- 六、资产与计提
-- =====================================================================

-- 固定资产 / 无形资产（自动计提折旧/摊销）
CREATE TABLE fixed_assets (
  id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id               UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  name                    VARCHAR(100) NOT NULL,
  category                VARCHAR(20) NOT NULL,         -- fixed 固定资产 / intangible 无形资产
  original_value          NUMERIC(14,2) NOT NULL,       -- 原值
  residual_rate           NUMERIC(5,4) NOT NULL DEFAULT 0.05, -- 残值率
  useful_life_months      INT NOT NULL,                 -- 使用年限（月）
  depreciation_method     VARCHAR(20) NOT NULL DEFAULT 'straight', -- straight 直线法
  monthly_depreciation    NUMERIC(14,2) NOT NULL,       -- 月折旧额
  accumulated_depreciation NUMERIC(14,2) NOT NULL DEFAULT 0,
  status                  VARCHAR(20) NOT NULL DEFAULT 'active', -- active / fully / disposed
  created_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 计提记录（折旧/摊销/工资社保/预提）
CREATE TABLE accruals (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id  UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  period     CHAR(7) NOT NULL,                          -- YYYY-MM
  type       VARCHAR(30) NOT NULL,                      -- depreciation / amortization / payroll / accrual
  amount     NUMERIC(14,2) NOT NULL,
  source_id  UUID,                                      -- 来源（fixed_assets.id / employees）
  voucher_id UUID REFERENCES vouchers(id),
  status     VARCHAR(20) NOT NULL DEFAULT 'posted',     -- posted / reversed
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- =====================================================================
-- 七、原始凭证（发票/银行回单/合同/收据）
-- =====================================================================

CREATE TABLE source_documents (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  type            VARCHAR(20) NOT NULL,                 -- invoice / receipt / contract / other
  file_url        VARCHAR(500),                         -- 影像/版式文件
  ocr_text        TEXT,                                 -- OCR 文本
  structured_data JSONB,                                -- 数电票 XML 结构化数据 / 回单字段
  invoice_no      VARCHAR(50),                          -- 发票号码（查重）
  invoice_code    VARCHAR(50),                          -- 发票代码
  amount          NUMERIC(14,2),                        -- 价税合计
  tax_amount      NUMERIC(14,2),                        -- 税额
  issue_date      DATE,
  seller          VARCHAR(200),                         -- 销方
  buyer           VARCHAR(200),                         -- 购方
  verify_status   VARCHAR(20) NOT NULL DEFAULT 'unverified', -- unverified / verified / abnormal
  voucher_id      UUID REFERENCES vouchers(id),         -- 生成/关联的会计凭证
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_source_invoice ON source_documents(tenant_id, invoice_no)
  WHERE invoice_no IS NOT NULL;                         -- 发票查重

-- =====================================================================
-- 八、税务
-- =====================================================================

-- 税务申报（算税 + 生成申报表 + 用户导入）
CREATE TABLE tax_declarations (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id   UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  tax_type    VARCHAR(30) NOT NULL,                     -- vat / surcharge / cit / iit / stamp
  period      CHAR(7) NOT NULL,                         -- YYYY-MM 或 YYYY-Q
  tax_base    NUMERIC(14,2),                            -- 计税依据
  tax_amount  NUMERIC(14,2) NOT NULL DEFAULT 0,         -- 应纳税额
  status      VARCHAR(20) NOT NULL DEFAULT 'pending',   -- pending / declared / paid
  deadline    DATE,                                     -- 申报截止日
  declared_at TIMESTAMPTZ,
  UNIQUE (tenant_id, tax_type, period)
);

-- 税务预警
CREATE TABLE tax_risks (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id  UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  type       VARCHAR(30) NOT NULL,                      -- tax_rate_low / mismatch / overdue / invoice
  level      VARCHAR(10) NOT NULL DEFAULT 'warn',       -- info / warn / danger
  message    VARCHAR(200) NOT NULL,
  status     VARCHAR(20) NOT NULL DEFAULT 'open',       -- open / handled
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- =====================================================================
-- 九、Agent 交互
-- =====================================================================

-- Agent 对话
CREATE TABLE agent_conversations (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id  UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  user_id    UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Agent 消息（文本 + 结构化卡片）
CREATE TABLE agent_messages (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  conversation_id UUID NOT NULL REFERENCES agent_conversations(id) ON DELETE CASCADE,
  role            VARCHAR(10) NOT NULL,                 -- user / agent
  content_type    VARCHAR(20) NOT NULL DEFAULT 'text',  -- text / kpi_card / summary_card / confirm_card
  content         TEXT,                                 -- 文本内容
  payload         JSONB,                                -- 结构化卡片数据
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Agent 任务（低置信度确认 / 对账 / 风险处理）
CREATE TABLE agent_tasks (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id  UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  type       VARCHAR(30) NOT NULL,                      -- confirm_voucher / reconcile / handle_risk
  source_id  UUID,                                      -- 关联对象（voucher/source_document/bank_transaction）
  confidence NUMERIC(5,2),                              -- 置信度
  status     VARCHAR(20) NOT NULL DEFAULT 'pending',    -- pending / done / dismissed
  result     JSONB,                                     -- 处理结果
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- =====================================================================
-- 索引（常用查询）
-- =====================================================================
CREATE INDEX idx_bank_trans_tenant_date  ON bank_transactions(tenant_id, trans_date);
CREATE INDEX idx_receivable_due          ON receivable_items(tenant_id, due_date, status);
CREATE INDEX idx_vouchers_period         ON vouchers(tenant_id, period, status);
CREATE INDEX idx_voucher_entries_voucher ON voucher_entries(voucher_id);
CREATE INDEX idx_source_tenant_type      ON source_documents(tenant_id, type);
CREATE INDEX idx_tax_decl_period         ON tax_declarations(tenant_id, period);
CREATE INDEX idx_agent_tasks_status      ON agent_tasks(tenant_id, status);
CREATE INDEX idx_payrolls_period         ON payrolls(tenant_id, period);

-- =====================================================================
-- 说明：
--   1) 多租户隔离建议生产配合 PostgreSQL RLS（Row Level Security），
--      按 tenant_id 过滤；本脚本以 tenant_id 外键 + 索引为基础。
--   2) 金额字段统一 NUMERIC(14,2)，满足绝大多数小企业账务（百万级金额）。
--   3) 如需支持"一人多企业"，可增 user_tenants 关联表替代 users.tenant_id。
-- =====================================================================
