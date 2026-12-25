# Design

## Context

见 `proposal.md`。intent 入口已能接收可选 `wx_id`，`speak_predict` 在正值时把该参数传给 Go 内部 GET；缺省读基础轨。确认续聊的 pending 不保存 `wx_id`，依赖当次请求 ContextVar。缺口在调用方没把人送进来，不在 talk 选轨。

## Goals / Non-Goals

**Goals:**
- 锁定 talk 只消费调用方给出的正 `wx_id`。
- 无身份保持基础轨；确认轮用当次请求身份。

**Non-Goals:**
- 不在本仓实现小智握手或 Flutter Bearer。
- 不按 `deviceNo` 反查 wx。
- 不按 Pro 权益自行改轨。

## Decisions

1. **身份只来自意图请求**  
   Go 把语音握手得到的 wx 写入 `wx_id`。talk 不信任会话外的猜测。备选「talk 按 deviceNo 反查」会在多家长场景选错人，否决。

2. **确认轮不把 wx 写入 pending**  
   小智每轮新开 chat WS，Flutter 长连接也以握手身份为准。确认请求必须再次带上同一 wx。pending 只保存对话状态。

3. **本仓以实现核对为主**  
   现有入口、schema、`speak_predict` 与 HTTP 客户端已按正 `wx_id` 传参。本变更以规格锁定和联调核对为主，不改选轨算法。

## Risks / Trade-offs

- [Go 尚未送入 wx] → 发版先 Go 再 Flutter；talk 在无 `wx_id` 时保持基础轨，行为可回退。
- [确认轮丢 wx] → 规格要求当次请求带 `wx_id`；Go 每轮从该连接握手身份填写。

## Migration Plan

1. 先发 Go：MCP 与可选 Bearer 能把 wx 写入 intent。
2. 再发 Flutter：登录语音带 Bearer。
3. talk 无需单独抢先发版；回滚时调用方停止传 wx，talk 自动回到基础轨。
