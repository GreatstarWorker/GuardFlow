# 第一章 绪论

## 1.1 研究背景
随着信息技术的飞速发展与大数据时代的全面到来，网络环境正经历着前所未有的复杂化变革。大数据技术在精准分析用户信息、满足个性化需求的同时，也显著加剧了潜在的网络安全风险 （《大数据时代计算机网络安全的有效防护_朱慧超.pdf》，第1页，第11行）。当前，计算机网络安全事故频发，攻击者利用大数据分析技术窃取用户隐私并破解密码，导致用户信息泄露的威胁日益严重 （《大数据时代计算机网络安全的有效防护_朱慧超.pdf》，第1页，第12-14行）。

在特定的网络应用场景中，如工业控制系统（ICS）与天地一体化网络，安全挑战尤为严峻。工控网络与信息技术的深度融合，使得针对工业基础设施的攻击大幅增加，造成了巨大的经济与财产损失 （《一种基于半监督学习的工控网络入侵检测方法_张松清.pdf》，第1页，第560行）。而天地一体化网络由于流量具有自相似性、重尾分布等复杂特征，使得传统的异常检测方法难以精准识别其中的恶意行为 （《天地一体化智能网络异常流量检测_杨力.pdf》，第1页，第82行）。

与此同时，DDoS攻击、暴力破解及异常流量传输等行为持续影响着网络生态的稳定性。然而，传统的入侵检测系统（IDS）往往由于架构笨重，难以在普通PC、实验室主机或小型边缘节点等资源受限的环境中实现轻量化部署。这促使安全领域开始探索更具工程优势的方案。Go语言凭借其在高并发网络服务中的天然优势，为构建轻量级检测系统提供了新的可能。

## 1.2 研究意义

本课题旨在面向资源受限场景，设计并实现一套基于 Go 语言的轻量级智能网络流量异常检测系统，其研究意义主要体现在以下三个方面：

在理论意义层面，本课题探索了 Go 语言底层网络通信控制与机器学习算法在异常检测领域的融合应用。区别于传统的重型神经网络模型，本研究论证了在提取基于五元组信息的双向规范化 Flow Key 后，利用 XGBoost 等树模型同样能够高效完成高维流量特征的非线性映射，为轻量级网络异常检测提供了理论依据。

在工程意义层面，本课题打破了传统检测工具将数据采集与模型推理硬耦合的局限，提供了一套可落地的轻量级部署方案。通过构建“Go 采集控制平面”与“Python 智能推理平面”，并借助消息中间件实现异步解耦，有效解决了底层高频抓包与复杂算法推理之间的性能反压问题，为同类异构语言协同开发的安全工具提供了极具参考价值的工程架构。

在应用意义层面，本系统极大提升了小型网络、边缘计算节点以及实验网络环境中的安全感知与威胁响应能力。系统通过捕获本地网卡可见流量，能够在不依赖庞大系统级运行环境的前提下，有效识别各类已知攻击及未知异常行为，为普通用户和运维人员争取了宝贵的应急响应时间。

## 1.3 国内外研究现状

### 1.3.1 国内研究现状

近年来，国内在网络流量异常检测领域的研究取得了长足进展，重点集中在引入各类机器学习与深度学习算法以提升检测精度。例如，有研究将半监督学习引入工控网络入侵检测，充分利用未标记的流量特征，结合多种机器学习算法提升了异常检测的性能 。在应对复杂网络流量的自相似性和长相关性方面，部分研究提出利用信息熵来总结流量特征分布以初步筛选异常，并结合长短期记忆网络（LSTM）进行二次判定，有效处理了具有重尾分布特性的网络流量 （《天地一体化智能网络异常流量检测_杨力.pdf》，第1页，第82行）。

同时，随着边缘计算的兴起，轻量级异常检测逐渐成为国内学术界的关注热点。然而，目前国内的研究成果多侧重于纯算法层面的优化（如模型压缩、特征降维等），在系统工程化实现方面，尤其是利用 Go 语言等现代系统级编程语言构建完整、高性能的数据采集与实时分析流水线的研究相对较少。多数系统仍停留在离线实验或依赖繁重的 Java/C++ 传统框架阶段，难以直接在资源受限终端上快速部署。

在工控安全领域，张松清等探索了半监督学习的应用，通过结合标注特征与多种机器学习算法，提升了对工业网络异常流量的捕捉能力 （《一种基于半监督学习的工控网络入侵检测方法_张松清.pdf》，第1页，第561行）。目前，国内研究大多侧重于提升算法的准确率，而针对系统工程实现的轻量化研究，尤其是基于Go语言的高性能架构实践仍处于起步阶段。

### 1.3.2 国外研究现状

国外在智能检测算法的发展上起步较早，研究方向不仅涵盖了深度神经网络的创新，也对传统机器学习模型在特定场景下的自适应调优进行了深入探讨。在工程实践方面，国外安全社区和开源生态对新兴编程语言的接受度较高。Go 语言因其卓越的并发模型（Goroutine）和高效的网络库，已被广泛应用于各类云原生安全工具、高性能代理以及网络监控探针的开发中。

在轻量化与边缘部署的探索上，国外的部分研究开始反思深度学习模型由于参数庞大而带来的高延迟问题，逐渐倾向于在边缘侧采用 XGBoost、随机森林等计算代价更小的树状模型。这种“轻量级采集 + 树模型推理”的思路正在成为国外终端检测与响应（EDR）及轻量级网络探针的重要发展趋势。然而，如何进一步解耦采集与推理模块，并保证跨语言分类法（Taxonomy）的严格一致性，仍是当前亟待完善的工程挑战。

国外在网络流量预测与检测的跨界融合方面提供了诸多启示。例如，有研究提出了集成社交媒体数据（如Twitter）、天气及时间信息的混合AI预测模型，利用HMM提取时间序列模式，并采用SincNet卷积神经网络进行高精度预测 （《Hybrid AI model for social network-based flow prediction.pdf》，第1页，第832-835行）。这类研究展示了多源数据融合在提升模型泛化能力方面的潜力。此外，国外在轻量化部署与边缘安全领域对Go语言的应用较为广泛，不少新兴的安全工具开始利用Go的并发特性来替代传统的C++或Python方案，以实现在分布式节点中的快速部署与稳定运行。

## 1.4 论文结构安排
本论文共分为九章，具体安排如下：

- 第一章 绪论：阐述研究背景、意义及国内外研究现状。

- 第二章 相关技术与理论基础：本章旨在为系统的研发构建坚实的理论与技术支柱。

- 第三章 系统需求分析：对系统的功能性需求（采集、检测、汇总、可视化）及非功能性需求（性能、安全、部署）进行全面分析。

- 第四章 系统总体设计：构建“控制与采集平面”与“智能推理平面”分离的异构架构，设计数据流与通信机制。

- 第五章 网络流量采集与特征工程设计：详细介绍基于Go的数据包解析、流级聚合逻辑及61项运行时特征的提取过程。

- 第六章 异常检测模型设计与实现：阐述三级检测架构（监督边界、无监督偏离、细粒度分类）的设计与离线训练过程。

- 第七章 系统详细实现：展示后端状态机、Kafka解耦、安全加载协议及前端SSE推送的实现细节。

- 第八章 系统测试与结果分析：对系统的功能闭环、检测效果（ACC/REC/FPR）以及资源占用进行实测评估。

- 第九章 总结与展望：本章对全文研究工作进行复盘与总结。

# 第二章 相关技术与理论基础
本章主要阐述网络流量异常检测领域的相关理论与技术基础。首先介绍异常检测的基本概念与特征分析方法，随后梳理系统实现所依赖的 Go 语言并发机制、机器学习核心算法体系，以及用于架构解耦与前端通信的 Kafka 消息中间件和 SSE 推送技术。这些基础理论为后续系统的架构设计与工程化实现提供了理论支撑。

## 2.1 网络流量异常检测基本概念

网络流量异常检测旨在从海量的网络通信数据中，识别出偏离预期业务行为或具有已知恶意特征的流量模式。在理论定义上，正常流量是指符合网络协议规范、遵循正常业务交互逻辑且不具有破坏意图的数据传输；而异常流量则涵盖了由恶意攻击（如拒绝服务攻击、渗透探测）或网络设备故障引发的非预期数据流。

根据观察维度与检测粒度的不同，网络异常检测通常可分为以下三个层面：

主机级异常：侧重于终端或服务器内部的状态变化，如 CPU 异常飙升、异常进程启动或系统日志中的非授权访问记录。

流级异常：以网络会话（Session）为单位，通过分析通信双方在一段时间内的交互特征（如包长分布、传输速率）来研判异常，是当前多数网络层检测系统的核心切入点。

行为级异常：关注更宏观的时间序列与多节点交互拓扑，常用于发现潜伏期较长的僵尸网络（Botnet）或高级持续性威胁（APT）。

在实际网络环境中，常见的网络异常类型主要包括：利用海量请求耗尽目标资源的 DDoS 攻击、旨在获取系统服务暴露情况的端口扫描，以及通过反复尝试获取认证凭据的暴力破解等。

## 2.2 网络流量特征分析基础

特征工程是异常检测系统的数据基石，其目标是将底层无结构的原始比特流转化为模型可计算的结构化向量。

在网络流量分析中，五元组（源 IP 地址、目的 IP 地址、源端口、目的端口、传输层协议）是标识和区分不同网络通信会话的最基本属性。基于五元组，网络流量的特征提取主要分为包级（Packet-level）与流级（Flow-level）两种维度。单一数据包特征通常仅能反映瞬时通信状态，难以有效刻画网络扫描或拒绝服务等持续性行为模式；而流级特征则是将属于同一五元组的离散数据包聚合为会话，能够更深刻地反映通信双方的交互节奏与协议控制逻辑。

典型的流级统计特征主要包含以下几类：

- 规模类特征：包括流内数据包总数（包数）、累计传输字节数（字节数）以及流生命周期的持续时间。

- 时序类特征：主要关注相邻数据包的到达间隔（IAT），以及会话过程中的活跃与空闲时间分布。

- 协议类特征：如 TCP 协议中的 SYN（同步）、FIN（结束）、RST（重置）等控制标志位出现的频率，这些标志位往往能直接反映特定的攻击意图（如 SYN Flood）。

- 速率类特征：如整体吞吐速率（每秒字节数）以及上下行数据包的比例，可用于衡量通信的对称性与带宽占用情况。

## 2.3 Go语言及其并发机制

Go（Golang）是一种由 Google 开发的静态强类型、编译型系统级编程语言。其在语法设计上摒弃了传统面向对象语言的繁琐继承关系，强调代码的简洁性与工程可维护性。由于其出色的跨平台编译能力，Go 程序可以一键编译为独立的可执行文件，摆脱对庞大系统级运行环境的依赖，非常适合在普通 PC、实验室主机或边缘节点等资源受限的环境中进行轻量化部署。

Go 语言在高并发网络服务中具有天然优势，这主要得益于其内置的轻量级并发模型：

- Goroutine：是 Go 语言中的轻量级线程，由 Go 运行时（Runtime）进行调度。与操作系统级别的线程相比，Goroutine 的创建和上下文切换开销极小，使得程序能够轻松支持成千上万的并发任务。

- Channel：是 Goroutine 之间进行通信与同步的管道。Go 秉持“不要通过共享内存来通信，而应通过通信来共享内存”的并发哲学，Channel 为多任务间的数据流转提供了安全的通道。

- Select 机制：允许单个 Goroutine 同时监听多个 Channel 的数据读写状态，是构建非阻塞高频网络 IO 与状态机调度的核心语法基础。

在网络流量检测场景中，底层高频网卡抓包、包头解析以及流级聚合等计算密集型任务，极度契合 Go 语言的高效网络库与 Goroutine 并发特性。

## 2.4 机器学习异常检测方法概述

机器学习算法在处理高维流量特征与挖掘潜在威胁模式方面展现出了显著优势。在网络异常检测领域，算法通常分为监督学习与无监督学习两大阵营。

监督学习通过利用带有明确标签（正常或具体攻击类型）的数据集进行训练，促使模型学习特征与标签之间的非线性映射关系，并在已知攻击与正常流量之间划定明确的分类边界。这类模型的优点在于对已知特征的攻击（如已知模式的 DDoS、暴力破解）具有极高的识别准确率与分类细粒度，但缺点是泛化能力较弱，面对训练集之外的未知攻击时容易产生漏报。常见的监督模型包括随机森林（Random Forest）以及在处理表格型高维统计特征时表现优异的梯度提升树（如 XGBoost）。

无监督学习则无需依赖预先标注的标签，其核心思想是学习正常流量的数据分布形态，并将偏离该分布基线的样本判定为异常。这类模型的优势在于能够有效发现未知或零日（0-day）攻击，但由于缺乏标签指导，其判定结果通常仅提供异常偏离度，难以给出具体的攻击家族解释，且容易因正常业务的突发波动而产生误报。孤立森林（Isolation Forest）是该领域的典型算法，其通过随机划分特征空间来“隔离”异常样本，在处理高维空间局部离群点时具有较高的计算效率与鲁棒性。

在工程实践中，通常采用双引擎协同机制：利用监督模型快速识别已知的强特征攻击家族，同时结合无监督模型对未知可疑流量进行兜底发现，以此平衡系统的准确率与泛化能力。

## 2.5 Kafka消息中间件

Apache Kafka 是一种高吞吐量、低延迟的分布式流处理平台与消息中间件。它基于发布-订阅（Publish-Subscribe）模式设计，核心机制在于将数据的生产者（Producer）与消费者（Consumer）在时间与空间上进行完全解耦。

Kafka 的核心概念包括：

- Topic（主题）：是消息的逻辑分类，生产者将消息发送至特定的 Topic，消费者则从中订阅并读取数据。

- Producer（生产者）：负责将业务数据序列化并推送到 Kafka 集群中的指定 Topic。

- Consumer（消费者）：通过维护消费位点（Offset），按照自身处理能力从 Topic 中异步拉取数据。

在智能检测系统中，底层的高频网络抓包往往具有极强的突发性，而复杂的机器学习模型推理则属于计算密集型任务，两者在处理速率上存在显著差异。引入 Kafka 消息总线，能够有效解决高频数据采集与复杂算法推理之间的性能反压问题，平滑流量波峰，防止推理延迟阻塞底层采集侧，是异构语言（如 Go 与 Python）协同开发的安全工具中不可或缺的工程解耦架构。

## 2.6 SSE实时推送机制

SSE（Server-Sent Events）是一种基于 HTTP 协议的服务器向客户端单向推送数据的技术规范。在建立连接后，服务器可以通过持续保持该 HTTP 响应流处于打开状态，不断地向客户端发送事件流数据。

在前端态势感知界面的数据更新场景中，常见的技术方案有 HTTP 轮询、WebSocket 与 SSE。传统 HTTP 轮询需要客户端频繁发起请求，不仅实时性差，且会造成大量的无效网络开销。WebSocket 虽然支持全双工双向通信，但协议握手与帧维护相对沉重。相比之下，SSE 仅支持服务器到客户端的单向通信，天然契合日志广播与态势大屏等只读场景。

在异常检测系统中，控制指令通常具有明确的“请求-响应”生命周期，而检测状态的变更、流量统计摘要的刷新以及最新异常记录的下发，则属于典型的高频下行推送需求。在单向流机制下，SSE 展现出了比 WebSocket 更低的网络开销，能够大幅降低前端刷新的性能损耗，保障界面的实时与灵敏度。

# 第三章 系统需求分析

在明确了网络流量异常检测系统的理论基础与关键技术之后，本章将结合实际网络安全防护场景以及轻量级边缘部署的工程约束，对基于Go的轻量级智能网络流量异常检测系统进行全面的需求分析。需求分析是系统总体架构设计与模块开发的前提。本章主要从系统的总体建设目标出发，详细阐述系统的功能需求、性能需求、安全性需求以及部署需求，为后续的系统设计与实现提供明确的标准与量化依据。

## 3.1 系统总体建设目标
本系统旨在面向普通PC机、实验室主机及边缘计算节点等资源受限场景，设计并开发一套具备持续在线运行能力的轻量级智能网络流量异常检测系统。系统需在本地网卡侧完成底层流量的实时采集与流级聚合，利用轻量级机器学习模型完成异常流量的精准识别与结构化输出。最终形成包含流量抓包、特征提取、模型推理、结果告警与前端可视化的完整业务闭环，有效识别已知网络攻击及未知异常行为，为网络安全响应争取时间。

## 3.2 功能需求分析
为实现上述建设目标，系统在功能划分上需涵盖从底层数据接入到顶层用户交互的完整链路。系统功能需求主要包括流量采集、流量预处理与特征提取、智能检测、异常汇总与日志归档、以及前端可视化展示五大核心模块。

### 3.2.1 流量采集与预处理需求

流量采集与预处理模块是系统的数据入口，负责将原始网络报文转化为模型可识别的结构化特征。首先，系统需具备多协议网卡抓包能力，能够直接从指定本地网络接口实时捕获数据包，并解析IPv4、IPv6、TCP、UDP等常见底层网络协议。其次，在流级会话聚合方面，系统需以通信五元组为标识，将离散的数据包聚合为流级会话，并结合TCP显式标志位与空闲超时机制，实现会话生命周期的精确截断与定时输出。最后，在会话周期内，系统必须实时提取包规模、时序间隔、TCP标志位统计及速率等核心特征，并完成如无效值剔除与除零异常处理等数据清洗工作。

### 3.2.2 智能检测需求

智能检测是系统的核心业务模块，需利用机器学习算法实现对流级特征的异常判定。该模块采用双引擎协同判定机制，通过监督学习模型（如XGBoost）识别已知的强特征攻击家族，同时结合无监督学习模型（如孤立森林）对未知可疑流量进行兜底发现，从而大幅提升系统的泛化能力。在判定结果表达上，检测模块不能仅输出二元标签，必须提供结构化的判定信息，包括具体的攻击类型、判定分数、决策路径依据以及建议的处置动作。此外，为防止底层高频抓包被复杂的模型推理过程阻塞，流量侧与检测侧必须通过消息中间件实现异步解耦，确保整体链路的高效与稳定。

### 3.2.3 异常汇总与日志归档需求

为满足运行期数据聚合与持久化留痕的审计要求，系统需具备完善的异常汇总与日志归档功能。在在线监测过程中，后端需在内存里实时维护总检测流量数与异常流量数，支持按攻击类型进行分桶聚合，并保留最新的告警事件记录。对于被判定为威胁（即建议动作为告警或阻断）的流量记录，系统需实时将其追加写入JSONL格式的告警日志文件中。当系统运行停止后，本批次的全量检测结果将被统一归档保存，系统还需支持通过读取该历史种子文件进行检测场景复现与前端状态恢复。

### 3.2.4 前端可视化与控制需求

系统需提供图形化人机交互界面，直观反映网络流量的安全态势。前端大屏需实时呈现系统的当前运行状态、累计处理流量数、异常检出率以及各类型网络攻击的占比分布，并提供滚动更新的异常记录列表，展示威胁源、目标IP、触发时间与异常类型。在运行控制层面，界面需提供明确的启动、暂停和停止操作面板，通过REST接口向后端下发控制指令。为了保证界面的实时性并降低性能损耗，后端需利用SSE（Server-Sent Events）等单向流机制，持续向前端广播最新的统计快照与状态变更，避免前端高频轮询。

## 3.3 性能需求分析
作为一款定位为轻量级与在线实时的检测系统，本系统必须在资源占用、处理时效及检测精度三个维度满足严格的非功能性指标约束。

### 3.3.1 资源占用需求

系统需规避传统重型入侵检测系统对高性能服务器的依赖，以适应边缘计算场景的算力约束。在普通PC机或边缘设备上部署并处理正常规模网络流量时，系统整体的CPU占用率应严格控制在30%以下。同时，系统的核心常驻内存（包含Go采集主控与特征聚合缓存）需保持极简，整体运行时的内存占用应力求不超过200MB。

### 3.3.2 实时处理与检测效果需求

网络攻击具有极强的突发性，这要求系统必须具备低延迟的高并发数据流处理能力。从底层网卡捕获流量数据，经过特征提取与模型推理，直至产生异常预警的整体端到端延迟时间需控制在1秒以内。在保证实时性的前提下，系统的检测模型需达到工业可用的精度基线。针对涵盖DDoS、端口扫描、暴力破解等常见网络异常行为，整体检测准确率须不低于90%。在复杂背景流量环境下，系统需平衡精确率与召回率，将正常流量的误判率（FPR）控制在5%以内，并将实际攻击流量的漏报率（FNR）控制在3%以内。

## 3.4 安全性与可靠性需求
安全检测系统自身的安全性与运行稳定性是其正常发挥功能的基础保障。由于机器学习模型常采用序列化文件进行存储，系统在启动加载模型前，必须进行SHA-256哈希值校验与白名单目录验证，防止模型文件被恶意篡改导致任意代码执行。在运行过程中，系统需具备强大的异常输入容错能力，在面对残缺数据包、非法协议头或极端畸形流量时不得发生全盘崩溃；采集端需具备静默丢弃能力，推理端则需引入死信队列（DLQ）机制隔离问题数据。此外，系统的所有启停控制必须受限于严格的有限状态机管理（如仅允许“空闲-运行-暂停”的单向变迁），以防止高频重复点击导致的内部协程资源泄漏或文件锁冲突。

## 3.5 部署与轻量级需求
为了便于后续在各类异构终端上落地验证，系统的部署过程需满足一定的工程化要求。基于Go语言的静态编译特性，系统核心执行程序需能够一键编译为独立的可执行文件，实现跨平台兼容并摆脱对庞大系统级运行环境的依赖。系统的主控模块、模型推理服务与Web界面需支持模块化解耦，允许运维人员通过配置文件与环境变量灵活调整监听端口、网卡名称及模型路径等参数。在架构依赖上，系统应将环境依赖最小化，除必需的消息中间件与Python基础运行库外，坚决避免引入重型数据库或大型微服务框架，以贯彻轻量级部署的设计初衷。

# 第四章 系统总体设计

## 4.1 系统总体架构设计

本系统（GuardFlow）在架构设计上打破了传统检测工具将采集与推理硬耦合的模式，转而采用“控制与采集平面”与“智能推理平面”分离的异构架构。系统以 Go 语言作为性能支撑的核心控制后端，以 Python 作为算法推理的执行环境，并通过高性能消息中间件 Kafka 实现两者的异步解耦。

系统的宏观逻辑由流量采集、特征聚合、智能检测、统计汇总及可视化看板五个核心模块构成。通过这种分层设计，系统能够实现从底层网卡流量接入到前端态势感知的全链路自动化。

```mermaid
graph LR
    subgraph M1["流量采集与控制 (4.2.1)"]
        NIC["本机网卡"]
        Capture["采集控制平面"]
    end

    subgraph M2["流级聚合 (4.2.2)"]
        Agg["特征聚合引擎"]
    end

    subgraph MQ["Kafka 消息总线"]
        Topic["流量/推理主题"]
    end

    subgraph M3["智能检测 (4.2.3)"]
        Predict["Python 推理引擎"]
    end

    subgraph M4["汇总与日志 (4.2.4)"]
        Sum["Go 汇总/API"]
    end

    subgraph M5["可视化展示 (4.2.5)"]
        UI["Vue 运维看板"]
    end

    NIC --> Capture --> Agg --> Topic
    Topic --> Predict --> Topic
    Topic --> Sum --> UI
```

## 4.2 功能模块划分

### 4.2.1 流量采集与控制模块

该模块主要负责与底层网卡（NIC）或镜像流量接口对接。在实现上，通过 internal/state 维护系统的运行状态机（idle/running/paused），并由 capture/controller 驱动采集器的启停。这种设计确保了系统在捕获流量的同时，能对用户的控制指令做出微秒级的响应。

```mermaid
graph TD
    Main["cmd/server/main.go"] --> State["internal/state\n状态机"]
    Main --> Ctrl["capture/controller\n控制平面"]
    Ctrl --> Collector["internal/capture/collector\n驱动组件"]
    NIC["本机网卡"] --> Collector
```

### 4.2.2 流级聚合模块

该模块位于 Go 后端的逻辑层，负责将原始数据包（Raw Packet）按通信五元组聚合成流会话（Flow Session）。它不仅完成了数据从包级到流级的维度压缩，还负责实时计算包间隔、标志位分布等统计特征，并最终通过 Kafka Producer 将解析后的流记录推送至下游。

```mermaid
graph LR
    Collector["Collector (逻辑层)"] --> Producer["Kafka Producer"]
    Producer --> Raw["guardflow.raw.packets"]
    Producer --> Parsed["guardflow.parsed.flows"]
```

### 4.2.3 智能检测与安全加载模块

智能检测模块由 Python 在线推理服务承担，具备严格的启动预检（Preflight）机制。在加载模型 Bundle 前，系统会强制校验文件的哈希值、权限及分类法（Taxonomy）契约，防止加载被篡改的恶意模型包。在运行期，它从 Kafka 消费流记录，利用双引擎模型执行异常决策，并将结果反馈至消息链路。

```mermaid
graph TD
    Parsed["Parsed Topic"] --> Predictor["python/service/predictor.py"]
    Bundle["Model Bundle"] --> Predictor
    Taxonomy["taxonomy.json"] --> Predictor
    Predictor --> Result["Result Topic"]
    Predictor --> DLQ["死信队列"]
```

### 4.2.4 异常汇总与日志模块

该模块负责对推理结果进行规范化处理（Normalize）及实时汇总。它在内存中维护统计摘要，并根据判定的危险等级执行分级落盘：对于高危告警实时写入 alerts.jsonl，而全量运行记录则在检测任务停止时导出为结果日志。

```mermaid
graph TD
    Result["Result Topic"] --> Consumer["Kafka Consumer"]
    Consumer --> Summary["internal/summary/tracker"]
    Summary --> Alert["Alert Log (实时)"]
    Summary --> ResultLog["Result Log (停止时)"]
    Summary --> Hub["SSE Hub / API"]
```

### 4.2.5 可视化展示模块

前端看板通过 Vue 框架构建，利用 EventSource 监听后端的 SSE 广播流。它实时呈现检测状态、攻击类型分布及最新异常记录，并为用户提供直观的操作反馈链路。

```mermaid
graph LR
    API["Go REST/SSE API"] -- 推送数据 --> SSE["Vue EventSource"]
    SSE --> Dashboard["态势看板"]
    Dashboard --> Controls["控制面板"] -- 控制指令 --> API
```

## 4.3 数据流设计
本系统的数据流设计遵循“逐级抽象、异步中转”的原则，确保从底层海量报文到高层业务决策的转化效率。

数据流始于网卡的流量捕获，在 Go 采集模块中完成 L3/L4 报头解析后生成原始包记录（RawPacket）。随后，数据按五元组进行聚合，当满足超时或完成条件时，转化为 FlowRecord 进入 Kafka 主题。Python 推理服务消费该记录，执行特征对齐与双引擎判定，并将包含判定分数和原因码的结果写回。若输入存在格式非法或关键字段缺失，脏数据会被直接隔离并打入死信队列，避免主干服务崩溃。最后，Go 后端消费者获取正常推理结果，更新摘要统计并触发 SSE 广播，完成从“包”到“告警”的完整生命周期。

```mermaid
flowchart TD
    Start["开始检测 / collector 运行"] --> Capture["网卡抓包"]
    Capture --> Decode["解析 L3/L4 包头与基础字段"]
    Decode --> Raw["生成 RawPacket"]
    Raw --> RawKafka["写入 Kafka: guardflow.raw.packets"]
    Decode --> Aggregate["按五元组聚合 FlowRecord"]
    Aggregate --> Flush{"流超时或完成?"}
    Flush -- 否 --> Capture
    Flush -- 是 --> ParsedKafka["写入 Kafka: guardflow.parsed.flows"]
    ParsedKafka --> Predictor["Python predictor 消费流记录"]
    Predictor --> Preflight["模型预检"]
    Preflight --> FeatureAlign["特征对齐 + taxonomy 校验"]
    FeatureAlign --> Decision["双引擎决策"]
    Decision --> ResultKafka["写入 Kafka: guardflow.infer.results"]
    ResultKafka --> GoConsumer["Go result consumer"]
    GoConsumer --> Normalize["结果规范化处理"]
    Normalize --> Summary["summary tracker 更新统计"]
    Summary --> SSEPush["SSE 广播 summary/status"]
    SSEPush --> Frontend["Vue Dashboard 实时刷新"]
```

## 4.4 模块间通信机制设计
为保障系统的稳定性与扩展性，系统针对不同业务场景设计了三种通信机制：

进程内高效协同（Go 内部）： 对于状态机的状态迁移（如 Start/Stop 指令），采用 Go 的结构体组合与同步机制，确保控制指令能即时下发至采集协程。

跨语言异步解耦（Go & Python）： 利用 Kafka 消息总线连接 Go 采集端与 Python 推理端。这种发布-订阅模式不仅平滑了流量波峰，防止推理延迟反压采集侧，还允许系统在不停止抓包的情况下动态重启或升级推理服务。

单向实时推送（后端 & 前端）： 在态势展示环节，采用 SSE（Server-Sent Events）机制代替传统的 HTTP 轮询。控制指令具有明确的“请求-响应”生命周期，采用标准 HTTP POST 接口；而后端 SSE Hub 会在状态变更或统计更新时主动推送 JSON 载荷，大幅降低了网络开销并提升了前端刷新的灵敏度。

```mermaid
sequenceDiagram
    participant FE as Vue Dashboard
    participant API as Go API Server
    participant COL as Collector
    participant PY as Python Predictor
    participant SUM as Summary Tracker
    participant SSE as SSE Hub

    FE->>API: POST /api/detect/start
    API->>COL: 恢复采集循环
    API-->>FE: 状态更新 (running)

    loop 实时检测链路
        COL->>COL: 流量聚合为 FlowRecord
        COL->>PY: (Kafka) 推送已解析流
        PY->>PY: 特征对齐与双引擎判定
        PY->>SUM: (Kafka) 推送推理结果
        SUM->>SSE: 触发摘要更新广播
        SSE-->>FE: 推送实时统计/告警
    end
```

## 4.5 核心数据结构与接口设计

### 4.5.1 共享分类法（Taxonomy）同步机制

为确保跨语言组件（Go, Python, Vue）对攻击类型的理解完全一致，系统设计了基于 taxonomy.json 的单一事实源（SSoT）机制。所有组件的分类代码均由该源文件自动派生生成，从工程规范上杜绝了人工硬编码带来的潜在 Bug，避免了传统系统中前后端字典不一致导致的“幽灵告警”问题。

```mermaid
graph LR
    Tax["taxonomy.json\n(单一事实源)"] --> Sync["scripts/sync_taxonomy.sh\n(同步脚本)"]
    Sync --> Go["internal/model/taxonomy_generated.go"]
    Sync --> Web["web/src/generated/taxonomy.json"]
    Tax --> Runtime["Python 推理服务校验"]
```

### 4.5.2 核心消息结构

流记录规范（FlowRecord）： 封装了通信五元组、时间戳及 features 键值映射。KV 形式的设计赋予了特征工程极高的灵活性，便于在模型迭代时无损调整特征维度，而无需修改 Go 侧的序列化结构。

推理结果规范（InferResult）： 除了基础的二分类得分外，还包含第一、第二引擎的具体分值（engine1_score, engine2_score）及最终判定（final_decision）。特设的 reason_code 字段极大提升了告警的可审计性，帮助运维人员快速定位决策依据。

### 4.5.3 对外接口定义

后端对外暴露的 REST 接口采用统一的信封结构返回，即包裹在 success、data、error 字段中。核心接口包括状态控制类（/api/detect/start|pause|stop）及数据查询类（/api/detect/status|summary）。通过规范化的 JSON 结构，前端能以统一的逻辑拦截器处理所有网络请求的异常情况。通过 SSE 长连接接口（/api/detect/stream），前端可获取流式的增量快照，实现态势看板的“零感知”更新。

# 第五章 网络流量采集与特征工程设计

网络流量采集与特征工程是异常检测系统的数据基石，其核心任务是将底层网卡中高速传输的无结构原始比特流，转化为机器学习模型可稳定计算的结构化特征向量。本章详细阐述基于Go语言的轻量级采集方案，剖析从数据包解析、流级聚合到特征流水线的完整设计逻辑，并明确系统在线运行与离线训练的特征预处理边界。

## 5.1 流量采集方案与数据流向设计

为实现轻量化与实时性的设计目标，本系统在 Go 后端进程中直接集成了采集模块，避免了调用外部重型组件带来的资源开销。系统数据流向遵循“底层捕获-解析校验-异步分发”的原则。

在底层捕获阶段，系统调用 pcap.OpenLive 接口绑定宿主机指定的网络接口（如 en0），并开启混杂模式。需要明确的是，系统在此模式下主要监听该网卡可见的网络报文，而非交换网络环境下的全量流量 。捕获到的报文通过 gopacket 库暴露为应用层处理通道。

在采集循环中，系统首先执行采集控制器暂停状态检查：若控制器标志位显示为暂停，则跳过当前报文处理，降低非工作态的 CPU 损耗 。对于合法报文，解析引擎依次提取网络层（IPv4/IPv6）与传输层（TCP/UDP）首部元数据。解析后的数据被拆分为两条并行链路：一条生成包含基础元数据的 RawPacket 记录并写入 Kafka；另一条则进入流聚合引擎，用于构建高维会话特征。

```mermaid
flowchart LR
    NIC["本机网卡 NIC<br/>CAPTURE_DEVICE=en0"] --> Pcap["pcap.OpenLive<br/>snaplen=1600 / promisc=true"]
    Pcap --> PacketSource["gopacket.PacketSource<br/>Packets() channel"]
    PacketSource --> Collector["internal/capture/collector.Run<br/>采集循环"]

    Collector --> Pause{"Controller.IsPaused()?"}
    Pause -- 是 --> Drop["跳过当前 packet<br/>不发布 RawPacket / FlowRecord"]
    Pause -- 否 --> Parse["解析 IPv4/IPv6 + TCP/UDP<br/>提取 packetMeta"]

    Parse --> Raw["RawPacket<br/>ts / 五元组 / size / packet features"]
    Parse --> FlowAgg["flowSession 聚合<br/>协议 + 双端点规范化 key"]

    Raw --> MarshalRaw["json.Marshal"]
    FlowAgg --> Flush{"FIN/RST 或 idle timeout<br/>或采集关闭 flushAll"}
    Flush -- 否 --> Collector
    Flush -- 是 --> Flow["FlowRecord<br/>五元组 + 计数 + features map"]

    Flow --> MarshalFlow["json.Marshal"]
    MarshalRaw --> SaramaRaw["Sarama SyncProducer"]
    MarshalFlow --> SaramaFlow["Sarama SyncProducer"]

    SaramaRaw --> RawTopic["Kafka Topic<br/>guardflow.raw.packets"]
    SaramaFlow --> ParsedTopic["Kafka Topic<br/>guardflow.parsed.flows"]
    ParsedTopic --> Predictor["Python predictor<br/>特征对齐 + 推理"]
```

## 5.2 数据包解析与流级聚合逻辑

单一数据包仅能反映瞬时通信状态，难以刻画扫描或拒绝服务等行为模式。本系统基于流量五元组信息构造双向规范化的 Flow Key，实现对会话的精确聚合 。

聚合逻辑的核心在于：系统提取报文的协议类型、源地址、目的地址、源端口及目的端口后，对两个端点信息进行字典序排列，从而生成唯一的双向规范化 Flow Key。这种处理方式确保了同一 TCP 或 UDP 会话中的请求与响应报文能够落入同一个 flowSession 对象中，而报文的原始方向性则作为 FlowRecord 的顶层字段予以保留。

在会话生命周期管理方面，系统采用双重触发机制控制流记录的输出。一方面是显式结束信号检查，当检测到 TCP 协议的 FIN 或 RST 标志位时，系统立即将当前会话转换为 FlowRecord 并销毁内存缓存 ；另一方面是隐式超时检查，利用定时巡检机制清理超过空闲阈值（Idle Timeout）的静态会话，确保内存占用可控并兼顾检测时效性。

```mermaid
flowchart TD
    Start["收到 gopacket.Packet"] --> Meta["parsePacket(packet)<br/>提取时间戳、IP、端口、协议、长度、TTL、窗口、TCP flags"]
    Meta --> IsIP{"是否存在 IPv4/IPv6 层?"}
    IsIP -- 否 --> Ignore["返回 nil<br/>非 IP 包安全忽略"]
    IsIP -- 是 --> Transport{"传输层类型"}

    Transport -- TCP --> TCPMeta["协议=TCP<br/>读取 src/dst port、window、FIN/SYN/RST/PSH/ACK/URG/ECE/CWR"]
    Transport -- UDP --> UDPMeta["协议=UDP<br/>读取 src/dst port"]
    Transport -- 其他 --> UnknownMeta["协议=UNKNOWN<br/>端口=0 / protocolCode=0"]

    TCPMeta --> RawPacket["生成 RawPacket 并发布 raw topic"]
    UDPMeta --> RawPacket
    UnknownMeta --> RawPacket

    RawPacket --> Key["newFlowKey(protocol, 双端点)<br/>按端点字符串排序形成双向会话 key"]
    Key --> Lookup{"sessions[key] 是否存在?"}
    Lookup -- 否 --> NewSession["创建 flowSession<br/>保存首包方向为 origin"]
    Lookup -- 是 --> Existing["读取已有 flowSession"]

    NewSession --> Direction["判断当前包是否为 forward"]
    Existing --> Direction
    Direction --> Update["consume(meta)<br/>更新包数、字节数、长度统计、IAT、active/idle、TCP flags、窗口"]

    Update --> Explicit{"TCP FIN 或 RST?"}
    Explicit -- 是 --> EmitFIN["toFlowRecord()<br/>删除 session<br/>立即输出 FlowRecord"]
    Explicit -- 否 --> Timeout{"ticker 到达时<br/>now - lastSeen >= idleTimeout?"}
    Timeout -- 是 --> EmitTimeout["flushExpired()<br/>输出超时 FlowRecord"]
    Timeout -- 否 --> Keep["保留 session<br/>等待后续 packet"]

    EmitFIN --> Kafka["JSON 序列化<br/>写入 guardflow.parsed.flows"]
    EmitTimeout --> Kafka
    Keep --> Start
```

## 5.3 特征预处理与特征工程流水线

特征工程流水线跨越了 Go 采集端与 Python 推理端，旨在通过工程约束降低由于线上线下环境差异导致的模型失效风险。

在 Go 采集端，系统实时提取包含规模、包长统计、时序间隔、协议标志位及速率比例在内的特征映射（Features Map）。需要指出的是，采集端生成的 map 包含了部分用于工程调试的全量字段（如 packet_len_var、src_port 等），这些字段虽未必被当前模型直接调用，但保留了系统后续扩展的能力 。此外，采集端会对 NaN 或 Inf 等非有限值执行零值清洗，确保传输数据的合规性。

在 Python 推理端，系统通过模型内置的 active_feature_keys 列表对接收到的 map 进行按需提取。这种机制降低了字段漂移和异常输入导致的线上线下不一致风险，增强了系统的工程鲁棒性。经过字段补全与类型校验后的合法特征向量，将被送入模型计算威胁分数。

```mermaid
flowchart LR
    PacketBits["Raw Bits<br/>链路层帧数据"] --> Decode["协议解析<br/>IPv4/IPv6、TCP/UDP、payload length、TTL、flags"]
    Decode --> Meta["packetMeta<br/>timestamp、src/dst、ports、protocol、size、window、flags"]

    Meta --> Session["flowSession 状态累积"]

    Session --> Basic["规模类统计<br/>flow_pkts、fwd/bwd_pkts、flow_bytes、fwd/bwd_bytes"]
    Session --> Length["包长类统计<br/>min、max、mean、std、var"]
    Session --> Time["时序类统计<br/>flow_iat、fwd_iat、bwd_iat、active、idle"]
    Session --> Proto["协议类统计<br/>protocolCode、src/dst_port、TCP flag count、window bytes"]
    Session --> Rate["速率/比例类统计<br/>bytes_per_sec、pkts_per_sec、down_up_ratio"]

    Basic --> FeatureMap["features map[string]float64"]
    Length --> FeatureMap
    Time --> FeatureMap
    Proto --> FeatureMap
    Rate --> FeatureMap

    FeatureMap --> OnlineClean["在线清洗<br/>NaN/Inf -> 0<br/>空统计默认 0"]
    OnlineClean --> FlowRecord["FlowRecord.features<br/>61 项运行时特征"]
    FlowRecord --> Kafka["Kafka parsed topic<br/>JSON payload"]
    Kafka --> Align["Python predictor<br/>按 active_feature_keys 取值"]
    Align --> Validate{"字段完整且数值合法?"}
    Validate -- 否 --> DLQ["写入 DLQ<br/>guardflow.infer.results.dlq"]
    Validate -- 是 --> Vector["Feature Vector<br/>[]float64"]
    Vector --> Model["模型推理<br/>Engine1 predict_proba"]
    Vector --> Engine2{"Engine2 启用?"}
    Engine2 -- 是 --> Scaler["engine2_scaler.transform<br/>模型侧标准化"]
    Scaler --> Engine2Model["Engine2 anomaly score"]
    Engine2 -- 否 --> Result["InferResult"]
    Model --> Result
    Engine2Model --> Result

    Offline["离线训练数据 CSV"] -.-> OfflineBuild["python/train_model.py<br/>_build_feature_frame"]
    OfflineBuild -.-> Fill["pd.to_numeric<br/>NaN/Inf -> 0"]
    Fill -.-> TrainVector["训练特征矩阵"]
```

## 5.4 核心特征定义与维度分析
依据系统的特征工程流水线输出，结合离线训练模型所需的字段契约，本系统最终确立了包含61个特征维度的向量空间。这些特征不仅反映了流量的物理规模，更深刻刻画了通信双方的交互节奏与协议控制逻辑。为便于查阅与验证，表5-1列出了模型实际使用的核心特征维度、所属类别及其数学定义。

| 特征名称 | 所属类别 | 数学定义 / 工程描述 | 单位 |
| :--- | :--- | :--- | :--- |
| flow_duration | 时间时序 | end_time - start_time，流生命周期的持续时间 | ms |
| flow_pkts / flow_bytes | 规模统计 | 流内任意方向的总包数与总字节数 | 个 / byte |
| fwd_pkts / bwd_pkts | 规模统计 | 首包方向（正向）与反向的数据包数量 | 个 |
| fwd_bytes / bwd_bytes | 规模统计 | 首包方向（正向）与反向的累计字节数 | byte |
| packet_len_mean / std | 包长统计 | 会话内所有数据包长度的算术平均值与标准差 | byte |
| fwd_pkt_len_max / min | 包长统计 | 正向传输中数据包长度的极值（最大/最小值） | byte |
| flow_iat_mean / std | 时间时序 | 相邻任意方向数据包到达间隔（IAT）的均值与标准差 | ms |
| fwd_iat_max / min | 时间时序 | 正向相邻数据包到达间隔的极值 | ms |
| active_mean / idle_mean | 时间时序 | 活跃区间与空闲（超过Idle阈值）区间持续时间的均值 | ms |
| syn_flag_count | 协议特征 | TCP协议中SYN（同步）控制标志位出现的总次数 | 次 |
| fin_flag_count | 协议特征 | TCP协议中FIN（结束）控制标志位出现的总次数 | 次 |
| rst_flag_count | 协议特征 | TCP协议中RST（重置）控制标志位出现的总次数 | 次 |
| down_up_ratio | 比例特征 | bwd_pkts / fwd_pkts，反映上下行数据包比例 | 无量纲 |
| bytes_per_sec | 速率特征 | flow_bytes / (flow_duration / 1000)，整体吞吐速率 | byte/s |
| protocol / dst_port | 协议特征 | 网络协议编码（如TCP=6）与首包方向目的端口号 | 编码值 |
| init_fwd_win_bytes | 协议特征 | 正向首个TCP报文的窗口大小（Window Size） | byte |

通过上述多维度的特征提取，系统能够有效区分正常业务流量与恶意攻击流量。例如，暴力破解往往表现为特定 dst_port 下的高频次、固定 packet_len_mean 的短连接；而慢速DDoS攻击（如Slowloris）则会显著拉高 flow_duration 与 flow_iat_max，并在 syn_flag_count 上呈现异常。特征维度的全面性为后续机器学习模型的精准分类奠定了数据基础。

# 第六章 异常检测模型设计与实现

网络流量异常检测在实际工程落地时，面临着复杂的多目标博弈：既要对已知攻击保持高准确率，又要具备对未知异常的发现能力，同时还需提供细粒度的告警解释。传统的单一分类器或纯无监督模型往往顾此失彼。为此，本章针对系统的在线实时运行需求，提出并实现了一种三级组合式异常检测架构。本章将详细论述检测任务的定义、数据集构造、模型选型依据，并完整阐述从离线多阶段训练到在线推理集成的工程链路。

## 6.1 检测任务分解与架构定义
若将网络流量检测简单视为“正常与异常”的二分类任务，虽能在有限测试集上获得高分，却难以应对真实网络中多变的未知流量，也无法为运维人员提供具体的攻击定位。因此，系统在设计之初，便将单一的检测需求解耦为三个相互递进的子任务：

1. 粗粒度的主边界判定（第一引擎）：利用监督学习，在已知攻击与正常流量之间划定明确的分类边界，快速剥离出高置信度的恶意流量与良性流量。

2. 分布外异常的补充发现（第二引擎）：针对主模型判定置信度较低（即落在灰区或被判定为正常但在特征上存在偏离）的样本，利用无监督算法进行二次异常评分，补足系统对未知可疑行为的覆盖能力。

3. 高置信攻击的细粒度定性（第三模型）：对于已被主引擎确认为攻击的流量，进一步执行封闭集多分类，输出具体攻击家族（如 DDoS、暴力破解等），提升告警的可解释性。

基于上述任务分解，系统各模型在在线环境下的职责实现了严格的物理与逻辑隔离。


| 模型 | 学习目标 | 数据来源 | 在线职责 |
| :--- | :--- | :--- | :--- |
| 第一引擎 | Benign 与 Attack 主边界 | 强特征攻击集 + Benign 基线 | 输出 `engine1_score` 并完成主路由 |
| 第二引擎 | routed 区域中的异常偏离 | Benign 基线及 routed 评估样本 | 补充识别未知异常 |
| 第三模型 | 支持家族之间的细粒度差异 | 第一引擎高阈值回放后的支持家族样本 | 输出可信 `attack_type`，低置信回退 |

## 6.2 数据分布构建与阶段性采样

模型的有效性直接受制于训练数据的采样质量。为避免数据泄露和语义混淆，本系统在构建数据集时，严格遵循了“按职责切分、按分布构造”的原则。

主模型（第一引擎）的数据集采用“强特征攻击集 + Benign 基线”的组合方式。基线数据由 500,000 条纯净 benign 样本构成，用以锚定正常流量的统计学特征；攻击样本则包含 735,942 条数据，覆盖了 HTTP/UDP DDoS、慢速攻击及暴力破解等主要强特征攻击类型。训练阶段引入了家族权重平衡策略，防止模型向高频攻击簇过度倾斜。

与主模型不同，第二引擎的关注点在于“偏离度”而非“标签”。因此，其训练过程仅依赖 Benign 基线数据来拟合正常分布，并在离线评估时，使用第一引擎未能高置信命中的 OOD（Out-of-Distribution）样本（如潜伏渗透流量、Botnet 流量）来校准异常分数阈值。

对于第三模型，其数据构造逻辑与传统多分类存在本质区别。由于在线部署时，第三模型仅接收被第一引擎判定为“攻击”的流量，若使用全量数据进行训练，会导致严重的训练/推理分布错位。因此，系统通过第一引擎对原始数据进行“高阈值回放”，筛选出 engine1_score >= high_threshold 的子集，进而提炼出区分度较高、样本充足的首版支持家族（如 ddos_hoic, ftp_bruteforce 等）作为第三模型的专属训练与验证集。

## 6.3 算法选型与轻量化权衡
针对上述检测任务，系统并未盲目堆叠深度学习算法，而是立足于边缘设备与普通 PC 的算力约束，选用了基于树模型与隔离森林的轻量化组合方案。

深度学习网络（如 CNN、RNN 或 Attention 机制）在处理原始报文字节流时具有显著优势，但往往伴随庞大的参数量与较高的推理延迟。而在本系统中，第五章所提取的输入已经是高度结构化的流级统计特征（如包长方差、到达间隔、TCP 标志位占比等）。这类包含密集数值分布的表格型（Tabular）数据，天然适合基于梯度提升的树模型（Gradient Boosting Decision Trees）。

因此，第一引擎与第三模型均采用了 XGBoost。其优势在于能够高效捕捉高维统计特征间的非线性交互，且对特征缺失值具备一定的容忍度，同时在 CPU 环境下拥有极短的推理耗时，完美契合了在线流量检测的时效性需求。

第二引擎选用 IsolationForest（孤立森林）。作为一种无监督异常检测算法，其核心思想是通过随机划分特征空间来“隔离”样本。异常样本由于数量较少且特征差异大，往往在较浅的树层级即被孤立。该特性使其在刻画高维空间中的局部离群点时，具有优于传统 One-Class SVM 的计算效率与鲁棒性。

## 6.4 级联训练流程与阈值寻优
为了保证三个模型在实际部署时能够协同工作，系统设计了一条多阶段流转的级联训练流水线，使各引擎的阈值语义能够实现闭环对齐。

```mermaid
flowchart LR
    A[强特征攻击集] --> B[第一引擎训练数据]
    C[Benign 基线] --> B
    B --> D[训练第一引擎<br/>XGBoost Benign vs Attack]
    D --> E[选择 high / low 阈值]

    C --> F[第二引擎训练数据]
    F --> G[训练第二引擎<br/>Isolation Forest<br/>学习 benign 偏离模式]

    D --> H[高阈值回放训练集与验证集]
    E --> H
    H --> I{engine1_score >= high_threshold<br/>且属于支持家族?}
    I -- 是 --> J[高置信支持家族集]
    I -- 否 --> K[过滤或作为边界/OOD 参考]

    J --> L[第三模型训练数据]
    L --> M[训练第三模型<br/>XGBoost 封闭集多分类]

    N[OOD 测试/验证集<br/>Bot / Infilteration 等] --> O[拒判阈值搜索]
    M --> O
    O --> P[attack_classifier_threshold]

    D --> Q[统一模型 Bundle]
    G --> Q
    M --> Q
    E --> Q
    P --> Q

    Q --> R[在线 Python 推理服务]
```

整个训练流水线可分为以下三个核心阶段：

主边界拟合与分流阈值确定：第一引擎完成拟合后，基于 ROC 曲线及设定的误报率容忍上限，确定高置信阈值（high_threshold）与低置信边界（low_threshold）。在当前的实际收敛配置中，为最大化确切拦截率，两者被设定为相同的 0.0535，从而将灰区范围压缩，使决策路径更加明确。

异常检测基线校准：基于选定的低置信边界，划分出 Routed 评估子集。IsolationForest 在完成 benign 数据拟合后，针对 Routed 子集进行分数映射评估，并选定 0.4724 作为异常判定阈值，确保未知行为触发告警的同时控制正常流量误报。

拒判阈值联合搜索：第三模型的分类器在支持家族数据集上完成训练后，引入独立的 OOD 验证集进行联合寻优。通过搜索，最终将分类置信度拒判阈值设为 0.9996。该极高的阈值保证了模型“宁可输出未知（uncertain），也不强行误报分类”，在支持家族识别率超过 99.9% 的同时，将 OOD 误贴标率压制在 5% 以下。

训练完成后，第一引擎模型、第二引擎模型及缩放器、第三模型及其对应的 Taxonomy 标签映射表、特征白名单等契约数据，被统一封装入 guardflow.pkl（Model Bundle）及其元数据 JSON 中，从而彻底消除了离线参数与在线配置脱节的风险。

## 6.5 三级检测架构与路由决策流
在完成多阶段训练与参数封装后，在线推理时的核心在于如何通过合理的路由机制将这三个引擎串联起来。系统设计了基于分数感知的动态路由决策逻辑，实现高低风险流量的梯次分流。

```mermaid
flowchart TD
    A[Feature Vector] --> B[第一引擎: XGBoost 二分类模型]
    B --> C[计算 engine1_score]

    C --> D{engine1_score >= high_threshold?}
    D -- 是 --> E[高置信已知攻击分支<br/>final_decision = known_attack<br/>action = block]
    E --> F[第三模型: XGBoost 细分类器]
    F --> G{分类置信度 >= attack_classifier_threshold?}
    G -- 是 --> H[输出支持家族 attack_type<br/>ddos_hoic / dos_hulk / ftp_bruteforce 等]
    G -- 否 --> I[回退 attack_type = attack_uncertain]

    D -- 否 --> J{engine1_score >= low_threshold?}
    J -- 是 --> K[可疑攻击分支<br/>final_decision = suspect_attack<br/>action = alert<br/>attack_type = attack_uncertain]

    J -- 否 --> L[Routed 分支<br/>交由第二引擎判断]
    L --> M[第二引擎: Isolation Forest]
    M --> N[计算 engine2_score]
    N --> O{engine2_score > engine2_anomaly_threshold?}
    O -- 是 --> P[未知异常<br/>final_decision = unknown_suspect<br/>action = alert<br/>attack_type = unknown_anomaly]
    O -- 否 --> Q[正常流量<br/>final_decision = benign<br/>action = pass<br/>attack_type = normal]

    H --> R[Kafka 推理结果主题]
    I --> R
    K --> R
    P --> R
    Q --> R
```

当一条流级特征向量输入系统时，路由机制按如下规则执行决策流转：
首先，输入向量交由第一引擎进行主判定。若模型输出的 engine1_score 达到 high_threshold（当前为 0.0535），则触发高置信拦截分支（final_decision = known_attack）。在此分支内，流量继续交由第三分类器进行研判；若多分类最大置信度超过 0.9996，则输出如 ddos_hoic 的细粒度标签，否则自动回退输出 attack_uncertain。该机制确保了系统对高危已知攻击的拦截绝不手软，同时对具体类型保持严谨。

若第一引擎分数低于阈值，则流量进入 Routed 辅助分支，交由第二引擎处理。第二引擎计算其异常偏离度 engine2_score，一旦越过 0.4724 的异常线，即标记为 unknown_suspect，触发预警（action = alert），并将类型归为 unknown_anomaly；若未越线，则最终确认为正常流量（benign）并予以放行。

这一架构的精妙之处在于利用 XGBoost 的快速推理：基于第一引擎承担高置信已知攻击的快速拦截，绝大多数 benign 进入 routed 分支由第二引擎进一步确认，快速处理 90% 以上的确切攻击与正常业务，而将相对昂贵的孤立森林计算仅分配给边界模糊的边缘样本，实现了算力分配与检测覆盖范围的最优平衡。

## 6.6 在线推理服务的集成与安全加固
理论上的检测模型若要转化为稳定的在线服务，必须解决运行态下的安全性、并发消费能力以及异常容错问题。本系统基于 Python 实现了独立的在线推理服务（Predictor），并通过 Kafka 消息队列与主控程序解耦。

### 6.6.1 模型安全校验与加载协议

由于 Python 生态中常用的序列化格式（如 Pickle）存在反序列化代码执行风险，系统在启动预测服务前，强制引入了前置检查（Preflight）机制。

```mermaid
sequenceDiagram
    participant S as 启动脚本 / Runtime
    participant P as Python Predictor
    participant FS as 模型文件与 Taxonomy
    participant K1 as Kafka parsed flows
    participant K2 as Kafka infer results
    participant DLQ as Kafka DLQ

    S->>P: 启动 predictor / --preflight
    P->>FS: 校验模型路径、allowlist、文件属主、权限
    P->>FS: 校验 MODEL_SHA256
    P->>FS: 加载 bundle 并检查 FEATURE_KEYS
    P->>FS: 校验 taxonomy 与 attack_classifier_label_mapping
    FS-->>P: 预检查通过

    P->>K1: 消费 FlowRecord
    K1-->>P: 返回流级特征记录
    P->>P: 校验字段、时间戳、端口、features
    alt 输入非法或特征缺失
        P->>DLQ: 写入死信队列
    else 输入合法
        P->>P: 构造 Feature Vector
        P->>P: 第一引擎计算 engine1_score
        alt 高置信已知攻击
            P->>P: 第三模型输出 attack_type 或 attack_uncertain
        else 可疑攻击灰区
            P->>P: 输出 suspect_attack / alert
        else routed 分支
            P->>P: 第二引擎计算 engine2_score
            P->>P: 输出 unknown_suspect 或 benign
        end
        P->>K2: 写入 InferResult
    end
```

正如时序图所示，服务在加载模型文件前，会严格验证文件的绝对路径许可（Allowlist）、文件属主权限、以及预先配置的 MODEL_SHA256 散列值。不仅如此，系统还会深度反序列化校验 Metadata 中的契约字段（如激活特征键 active_feature_keys 必须是全局特征字典的合法子集，Taxonomy 映射必须存在回退标签等）。任何一项环境或安全指纹不匹配，均会导致启动阻断，从工程源头上杜绝了模型污染的可能。

### 6.6.2 推理决策逻辑的代码落地

在通过安全校验进入运行态后，系统从 Kafka guardflow.parsed.flows 主题中消费流级记录。为防止因网络脏数据导致的推理进程崩溃，推理函数不仅封装了多级路由结构，还内置了严格的字段合法性检查机制。

```python
def predict(record):
    features = validate_and_get_features(record)
    vector = [features[key] for key in active_feature_keys]

    engine1_score = model.predict_proba([vector])[0][1]
    engine2_score = None

    if engine1_score >= thresholds["engine1_high_threshold"]:
        final_decision = "known_attack"
        action = "block"
        reason_code = "E1_HIGH_CONFIDENCE"
        engine1_label = "Attack"

        attack_type = predict_attack_type(features, vector)
        if attack_type not in taxonomy:
            attack_type = "attack_uncertain"

    elif engine1_score >= thresholds["engine1_low_threshold"]:
        final_decision = "suspect_attack"
        action = "alert"
        reason_code = "E1_LOW_CONFIDENCE_SUSPECT"
        engine1_label = "Attack"
        attack_type = "attack_uncertain"

    else:
        engine1_label = "Benign"
        engine2_score = predict_engine2_score(vector)

        if engine2_score is not None and engine2_score > thresholds["engine2_anomaly_threshold"]:
            final_decision = "unknown_suspect"
            action = "alert"
            reason_code = "E2_ANOMALY_DETECTED"
            attack_type = "unknown_anomaly"
        else:
            final_decision = "benign"
            action = "pass"
            reason_code = "E2_BELOW_ANOMALY_THRESHOLD"
            attack_type = "normal"

    return {
        "attack_type": attack_type,
        "engine1_score": engine1_score,
        "engine2_score": engine2_score,
        "final_decision": final_decision,
        "action": action,
        "reason_code": reason_code,
    }
```

该核心代码忠实反映了 6.5 节论述的架构设计。通过该逻辑，单一维度的流特征被转化为高密度的业务判定结果（包含 engine1_score, final_decision, reason_code 等）。这不仅满足了后端执行拦截与放行动作的需要，更为前端仪表盘的动态展示和事后的溯源分析提供了充足的决策上下文。

对于少数因报文解析截断导致特征维度缺失、或者 JSON 结构损坏的恶意非法输入，Python 推理服务会触发异常捕获，并直接将错误原因连同原始摘要打包写入 Kafka 的死信队列（DLQ），确保在线主干消费链路不会被毒化样本阻塞。

# 第七章 系统详细实现
在完成系统总体架构与算法模型设计后，本章重点论述 GuardFlow 系统的具体工程落地过程。系统在实现上规避了单体架构的耦合缺陷，依据模块职责划分为 Go 语言主控后端、Python 在线推理服务与 Vue 前端可视化面板。本章将自底向上，详细剖析数据结构、采集调度、异步解耦、安全推理及前端通信的具体编码实现。

## 7.1 工程结构与核心数据结构实现
为支撑轻量级与易部署的工程目标，GuardFlow 的代码组织遵循高内聚与低耦合原则。系统核心数据结构是串联异构语言模块的契约基础。

### 7.1.1 项目目录与模块挂载

Go 后端作为控制面入口，由 cmd/server/main.go 负责状态机、Kafka 生产者/消费者、pcap 采集器及 API 路由的依赖注入与装配。核心业务逻辑下沉至 internal/ 目录，划分为 capture（抓包与流聚合）、kafka（消息队列封装）、state（并发状态管理）、stream（SSE 长连接）等子包。Python 推理侧则独立于 python/ 目录下，包含 predictor.py（在线服务入口）与 train_model.py（模型构建）。前端工程位于 web/ 目录，通过组合式 API 封装数据流向。

### 7.1.2 核心跨语言数据结构

在流量数据流转中，Go 侧通过提取五元组及统计量构建 FlowRecord，其实例化结构构成了系统的数据基线。

```go
type FlowRecord struct {
    ID          string             `json:"id"`
    Timestamp   time.Time          `json:"ts"`
    StartTime   time.Time          `json:"start_time"`
    EndTime     time.Time          `json:"end_time"`
    SrcIP       string             `json:"src_ip"`
    DstIP       string             `json:"dst_ip"`
    SrcPort     uint16             `json:"src_port"`
    DstPort     uint16             `json:"dst_port"`
    Protocol    string             `json:"protocol"`
    PacketCount int                `json:"packet_count"`
    ByteCount   int                `json:"byte_count"`
    Size        int                `json:"size"`
    Features    map[string]float64 `json:"features"`
}
```

模型侧的输出则被严格约束为 InferResult 结构。其中，除了保留基础的会话标识外，重点实现了双引擎决策字段的具象化，包括 engine1_score、engine2_score、final_decision 及 reason_code 等。这种富语义的结构体设计，不仅满足了二分类告警需求，更为前端溯源与日志审计提供了完备的上下文支撑。IsAttack 是 Python 输出的兼容字段，当前多与 block 语义绑定；Go 汇总以 Action 为主，alert/block 均视为告警。

```go
type InferResult struct {
    ID            string    `json:"id"`
    Timestamp     time.Time `json:"ts"`
    SrcIP         string    `json:"src_ip"`
    DstIP         string    `json:"dst_ip"`
    SrcPort       uint16    `json:"src_port"`
    DstPort       uint16    `json:"dst_port"`
    Protocol      string    `json:"protocol"`
    AttackType    string    `json:"attack_type"`
    Engine1Label  string    `json:"engine1_label"`
    Engine1Score  float64   `json:"engine1_score"`
    Engine2Score  *float64  `json:"engine2_score"`
    FinalDecision string    `json:"final_decision"`
    Action        string    `json:"action"`
    ReasonCode    string    `json:"reason_code"`
    IsAttack      bool      `json:"is_attack"`
    Score         float64   `json:"score"`
}
```

## 7.2 数据采集与运行期状态管理
在线抓包模块不仅需要高效吞吐网络报文，还必须受控于系统全局的运行状态机。

### 7.2.1 Pcap 抓包与会话生命周期

系统底层采集依赖 pcap.OpenLive 直接挂载本机指定网卡，并利用 gopacket.PacketSource.Packets() 暴露的数据包通道（Channel）进行无阻塞读取。

```mermaid
flowchart LR
    Pcap["pcap.OpenLive + gopacket PacketSource"] --> Loop["Collector Run Loop"]
    Loop --> Pause{"Controller.IsPaused?"}
    Pause -- 是 --> Drop["跳过当前 packet"]
    Pause -- 否 --> Parse["解析 IPv4/IPv6/TCP/UDP"]
    Parse --> Raw["PublishRaw -> guardflow.raw.packets"]
    Parse --> Agg["五元组流聚合"]
    Agg --> Flush{"FIN/RST 或 idle timeout"}
    Flush -- 是 --> Parsed["PublishParsed -> guardflow.parsed.flows"]
```

在采集循环（Collector Run Loop）中，系统采取了“轻解析、快聚合”的策略。合法 IP 包被初步解析后，会同步调用 PublishRaw 发送至原始包主题。针对流级聚合，系统未单独建立应用层的排队机制，而是直接在处理协程中维护五元组会话状态。当检测到 TCP 显式终止标志（FIN/RST）或命中空闲超时（idle timeout）阈值时，当前流状态将被固化为 FlowRecord，并通过 Sarama SyncProducer 同步发布至 Kafka。

### 7.2.2 并发状态机与任务调度

由于采集任务处于长连接监听状态，后端通过 internal/state/manager.go 实现了一套并发安全的有限状态机，避免了前端重复下发指令导致协程泄漏。

```mermaid
stateDiagram-v2
    [*] --> idle
    idle --> running: POST /api/detect/start
    running --> paused: POST /api/detect/pause
    paused --> running: POST /api/detect/start
    running --> idle: POST /api/detect/stop
    paused --> idle: POST /api/detect/stop
```

系统将运行期抽象为 idle、running 和 paused 三种互斥状态。状态机的切换直接驱动底层的 control.Pause() 与 control.Resume()。具体而言，当接收到 /api/detect/pause 指令时，采集协程不会被销毁，而是通过原子变量标记暂停状态，在随后的数据包迭代中直接执行 continue 跳过处理逻辑。接收到 stop 指令时，除取消运行上下文（Context）外，还会强制写出全量结果日志，确保数据完整落盘。

## 7.3 异步消息中间件与解耦实现
Go 采集端与 Python 推理端在计算密集度与 I/O 节奏上存在显著差异，系统通过引入 Kafka 实现了核心链路的异步解耦。

### 7.3.1 Topic 路由与契约

当前系统默认划分了四条核心消息通道，由 Go 端与 Python 端以 Consumer Group 形式协同消费。


| Topic | 默认值 | 生产者 | 消费者 | 策略 |
|---|---|---|---|---|
| Raw Packet | `guardflow.raw.packets` | Go Collector | 可选调试消费者 | Go 同步 producer，无显式 partition key |
| Parsed Flow | `guardflow.parsed.flows` | Go Collector | Python `guardflow-python` | Python `enable_auto_commit=false`，成功处理后手动 commit |
| Infer Result | `guardflow.infer.results` | Python Predictor | Go `guardflow-go` | Python producer `acks=all`、`enable_idempotence=true`、发送重试 |
| DLQ | `guardflow.infer.results.dlq` | Python Predictor | 人工/诊断消费者 | 非法 JSON、缺字段、推理异常进入 DLQ |


在生产与消费策略上，Go 侧以同步模式快速落库采集结果；而 Python 推理端由于涉及模型加载及复杂计算，其消费者配置了 enable_auto_commit=false，仅在单条流记录成功完成推理后执行手动提交。对于格式异常或推理崩溃的坏点记录，Python 端将其转储至 DLQ（死信队列），从而避免了“毒消息”阻塞主干业务流。

### 7.3.2 序列化与容错重试机制

为保证跨语言通信的数据一致性，流记录与推理结果均采用标准化 JSON 字节流进行序列化传递。

解析流 `guardflow.parsed.flows` 示例：

```json
{
  "id": "flow-7d83...",
  "ts": "2026-04-21T10:00:00Z",
  "src_ip": "192.168.1.20",
  "dst_ip": "10.0.0.5",
  "src_port": 51324,
  "dst_port": 80,
  "protocol": "TCP",
  "packet_count": 12,
  "byte_count": 9420,
  "size": 9420,
  "features": {
    "flow_duration": 82.3,
    "flow_pkts": 12,
    "flow_bytes": 9420,
    "syn_flag_count": 1,
    "dst_port": 80
  }
}
```

推理结果 `guardflow.infer.results` 示例：

```json
{
  "id": "flow-7d83...",
  "ts": "2026-04-21T10:00:01Z",
  "src_ip": "192.168.1.20",
  "dst_ip": "10.0.0.5",
  "src_port": 51324,
  "dst_port": 80,
  "protocol": "TCP",
  "attack_type": "unknown_anomaly",
  "engine1_label": "Benign",
  "engine1_score": 0.012,
  "engine2_score": 0.537,
  "final_decision": "unknown_suspect",
  "action": "alert",
  "reason_code": "E2_ANOMALY_DETECTED",
  "is_attack": false,
  "score": 0.537
}
```

此外，由于网络抖动或 Broker 短时不可用可能导致结果丢失，Python 侧的生产者（Producer）实现了显式的重试逻辑。配置了 acks="all" 与幂等性开启（enable_idempotence=True）的同时，在发送层面上封装了尝试次数控制与异常捕获，确保高置信告警结果能够可靠投递。

## 7.4 智能推理服务与安全集成
Python 推理模块（predictor.py）是 GuardFlow 检测能力的核心载荷点，其实现不仅聚焦于模型调用，更注重运行期的环境安全与防御回退。

### 7.4.1 Preflight 预检流水线

考虑到 Pickle 等模型序列化文件自带的代码执行风险，系统在正式接入 Kafka 消息流之前，强制前置了 Preflight 预检流水线。

```mermaid
flowchart TD
    A["--preflight"] --> B{"kafka-python 可用?"}
    B -- 否 --> X["启动失败"]
    B -- 是 --> C["解析 MODEL_PATH / MODEL_DIR"]
    C --> D{"模型路径在 MODEL_DIR 内?"}
    D -- 否 --> X
    D -- 是 --> E{"MODEL_SHA256 与 FEATURE_KEYS 存在?"}
    E -- 否 --> X
    E -- 是 --> F{"allowlist 通过?"}
    F -- 否 --> X
    F -- 是 --> G{"普通文件且非 group/world writable?"}
    G -- 否 --> X
    G -- 是 --> H{"owner uid/gid 匹配?"}
    H -- 否 --> X
    H -- 是 --> I{"SHA-256 匹配?"}
    I -- 否 --> X
    I -- 是 --> J["pickle 加载 ModelBundle"]
    J --> K{"active_feature_keys 是 FEATURE_KEYS 子集?"}
    K -- 否 --> X
    K -- 是 --> L{"taxonomy 与 attack_classifier 契约通过?"}
    L -- 否 --> X
    L -- 是 --> OK["输出 preflight JSON 并允许启动"]
```

预检逻辑涵盖了文件系统边界验证（挂载路径约束与权限检查）、资产完整性校验（SHA-256 对齐）以及内部契约核对。特别地，系统会解析模型内部的 active_feature_keys 与标签映射规则，并同单一事实源 taxonomy.json 交叉比对。任何契约不匹配、阈值非法或越权配置均会导致进程在启动阶段阻断，从工程层面上消除了受污染模型带来的潜在威胁。

### 7.4.2 在线推理及多阶决策

通过预检后，推理循环依次消费 guardflow.parsed.flows。系统依据模型元数据裁剪入参，执行第一引擎的粗粒度划定。在高置信命中已知攻击时，调用细粒度分类器判定具体类别；在跌入低分区间时，则交由第二引擎独立判定。若分类器映射结果缺失或阈值震荡，决策层会执行回退策略，统一覆写为 attack_uncertain 或 unknown_anomaly，确保输出结果的合法性闭环。

## 7.5 状态汇总与前端推送机制
检测结果生成后，系统通过聚合统计与实时推送机制，将后端瞬态事件转化为前端持久化的状态呈现。

### 7.5.1 API 接口规范与响应信封

系统管理平面暴露了标准化的 REST API，以统一的 JSON 响应信封（Envelope）包裹 success、data 与 error 字段。


| 路径 | 方法 | 参数 | 返回 | 语义 |
|---|---:|---|---|---|
| `/api/detect/start` | POST | 无 | `{status}` | `idle/paused -> running`，恢复采集 |
| `/api/detect/pause` | POST | 无 | `{status}` | `running -> paused`，采集循环跳过包处理 |
| `/api/detect/stop` | POST | 无 | `{status}` | `running/paused -> idle`，写出结果日志并取消运行上下文 |
| `/api/detect/status` | GET | 无 | `{status}` | 查询状态机当前值 |
| `/api/detect/summary` | GET | 无 | `Summary` | 查询总数、异常数、类型桶、最近记录 |
| `/api/detect/stream` | GET | SSE | `data: {status, summary}` | 推送状态与摘要快照，心跳为 SSE comment |

统计接口 /api/detect/summary 由内存中的 Tracker 提供支持。收到 Python 侧回传的 InferResult 后，Tracker 执行无锁（或细粒度锁）累加计算，维护全局的 anomaly 计数，并更新异常类型（byType）分桶内的 Top-N 最近告警记录。这种读写分离的内存汇总模式规避了引入重型时序数据库的开销。

### 7.5.2 SSE 长连接与容灾重连

实时数据流向前端采用了 Server-Sent Events (SSE) 机制，相较于 WebSocket，其在单向高频下行推送场景中开销更低。

```mermaid
sequenceDiagram
    participant PY as Python Predictor
    participant K as Kafka result topic
    participant GO as Go ResultConsumer
    participant T as Summary Tracker
    participant H as SSE Hub
    participant UI as Vue EventSource

    PY->>K: 写入 InferResult
    GO->>K: ConsumerGroup 消费结果
    GO->>GO: NormalizeInferResult
    GO->>T: Update summary
    GO->>H: Broadcast(summary)
    H-->>UI: data: {"status","summary"}
```

Go 后端维护了基于 Channel 的 Hub 结构，每当检测结果影响到概要数据或状态机发生跃迁时，触发全量活跃连接的广播。前端 useDetectStream.ts 利用 EventSource 监听数据变更，对视图层的 status 和 summary 代理变量进行响应式更新。

在网络异常断线重连方面，系统目前采用了固定延迟（3000ms）策略。即连接断开后，清空旧实例并启动定时器，恢复连接前会主动调用 /api/detect/summary 接口全量拉取一次历史快照以修正状态，随后重新挂载流连接，保障了监控面板在极端工况下的自愈能力。

# 第八章 系统测试与结果分析
本章对 GuardFlow 轻量级智能网络流量异常检测系统进行全面的测试与评估。测试工作分为四个主要部分：首先明确实验硬件、软件环境与数据来源；其次验证系统各功能模块的正确性与工程闭环；随后基于自然分布与平衡分布数据集评估双引擎模型的检测效果，并对误报与漏报的决策路径进行归因分析；最后测试系统在不同运行场景下的资源占用与实时性表现，以验证其轻量级部署的可行性。

## 8.1 测试环境与数据来源

为保证测试结果具备可复现性，本节对实验主机的软硬件环境、关键配置基线及测试数据来源进行统一界定。

测试依托于 Apple Silicon 架构主机进行，设备型号标识为 Mac16,10，搭载 10 核（4P + 6E）Apple M4 芯片与 16 GB 统一内存，操作系统为 macOS 26.4 (Darwin 25.4.0)。该环境同时承载了 Go 后端主控、Python 在线推理服务、Kafka 消息队列及前端开发服务的运行。

| 类别 | 项目 | 当前记录值 |
| :--- | :--- | :--- |
| 主机 | 设备类型 | Mac mini |
| 主机 | 型号标识 | Mac16,10 |
| CPU | 芯片 | Apple M4 |
| CPU | 核心数 | 10 核（4P + 6E） |
| 内存 | 统一内存 | 16 GB |
| 系统 | 操作系统 | macOS 26.4 |
| 系统 | 内核版本 | Darwin 25.4.0 |
| 架构 | CPU 架构 | arm64 |
| 网络 | 默认接口 | `en0` |
| 网络 | 默认网关 | `192.168.10.1` |

软件运行环境方面，Go 后端基于 go1.26.1 darwin/arm64 编译；Python 推理服务运行于 Python 3.14.4 虚拟环境中；前端基于 Node.js v25.8.0 与 npm 11.11.0 构建；消息总线采用 Homebrew 部署的 Kafka 4.2.0（本地端口 9092）。

系统的核心模型配置采用基于 xgboost 与 IsolationForest 的组合 bundle（SHA256: 64ca453ffcf2...），共提取 61 维流级统计特征，支持 ddos_hoic、ddos_loic_http、dos_hulk、ftp_bruteforce 和 ssh_bruteforce 五个已知攻击家族的高置信细粒度分类。

实验数据包含在线联调素材与离线评估数据集。总体检测效果评估使用 evaluate_natural.csv（共 901,047 条自然分布样本）作为主评估集，并以 evaluate_balanced.csv（共 59,462 条）作为平衡分布补充对照。细粒度分类与分布外（OOD）检测能力则分别通过独立的 supported_test.csv（315,635 条）、ood_validation.csv（93,063 条）与 ood_test.csv（286,191 条）进行隔离测试，以防止评估指标失真。

## 8.2 功能正确性测试
功能测试旨在验证系统能否在真实流量接入下实现从数据采集到界面展示的完整业务闭环，测试重点覆盖状态机调度、在线推理、接口通信及日志审计等核心链路。

采集与状态机调度
测试表明，系统可通过 REST 接口正确执行 idle -> running -> paused -> running -> idle 的状态迁移。在启动状态下，Go 采集器能够从 en0 接口捕获真实流量，剔除非 IP 报文，并按五元组生成标准化的流记录发送至 Kafka。在暂停与停止操作下，采集链路可被正确阻断，验证了后端控制平面的有效性。

REST/SSE 接口与前端展示
后端提供了规范的控制与查询接口，其中 SSE（Server-Sent Events）推送机制能够成功建连并即刻下发初始状态首包。SSE 维持每 10 秒下发一次 : ping 心跳，且在检测状态变化时可主动向连接通道写入当前 Summary 快照。前端 Vue 面板基于此数据实现了总流量、异常数量及异常类型分布的实时响应更新。

模型安全加载与典型判定
Python 推理模块在启动时能稳定通过 --preflight 预检，对模型路径、哈希值、属主权限及 taxonomy 契约执行强校验，非法时间戳或缺失字段的脏数据被成功显式拦截并打入死信队列（DLQ）。在正常推理中，系统能为已知攻击正确输出 known_attack 及其细分家族，对于触发引擎 2 的异常也能输出 unknown_suspect 告警。

日志归档与 Seed 回放
系统在运行期持续将 action="alert" 的结果追加至 alerts.jsonl，停止时则将全量结果汇总生成独立的时间戳日志（例如归档 70 行记录，含 12 条告警）。测试证实，通过 SUMMARY_SEED_PATH 重新加载历史日志后，前端界面可完美恢复此前运行的统计与告警分布，实现了检测数据的可回溯审计。

## 8.3 检测效果评估
在确保工程闭环的基础上，本节利用离线测试集对双引擎模型的检测精度进行量化评估。

### 8.3.1 总体检测指标

在自然分布的主评估集（evaluate_natural.csv）中，系统共处理 901,047 条样本，其中真阳性（TP）为 454,378，真阴性（TN）为 434,740，假阳性（FP，误报）为 11,929，假阴性（FN，漏报）为 0。

| 指标 | 主评估集 (Natural) | 补充对照集 (Balanced) |
| :--- | :--- | :--- |
| 总样本数 | 901,047 | 59,462 |
| 准确率 (Accuracy) | 0.9867 | 0.9907 |
| 精确率 (Precision) | 0.9744 | 0.9862 |
| 召回率 (Recall) | 1.0000 | 1.0000 |
| F1-Score | ~0.9870 | ~0.9930 |
| 误报率 (FPR) | 0.0267 | 0.0274 |

由测试结果可知，系统在二分类层面上保持了极高的召回率（1.0），漏报率为 0，F1-Score 达到 0.987，同时将良性流量误报率控制在约 2.67% 的水平。在平衡分布测试集中，各项指标呈现一致性规律，表明模型主干对已知分布的网络流量具备稳定的分辨能力。

### 8.3.2 支持家族细分类效果

对高置信拦截分支的进一步测试显示，系统对预设的五个支持家族（ddos_hoic, ddos_loic_http, dos_hulk, ftp_bruteforce, ssh_bruteforce）在二分类层面的命中率均达到 100%。

在细粒度标签判定上，DDoS 与 DoS 类攻击（如 hoic, hulk）的细分类准确率均超过 99.9%。ftp_bruteforce 的精准命中率略低，为 97.40%，剩余约 2.59% 的样本被系统降级判定为 attack_uncertain。这表明细分类模块的误差主要表现为安全回退，而非不同攻击家族之间的交叉误判。

### 8.3.3 分布外（OOD）检测效果

尽管系统在已知攻击上召回率极高，但对分布外（OOD）攻击的泛化检出效果仍存在显著局限。在针对 Infilteration 的验证集（93,063 条）中，系统仅识别出 1,876 条异常，二分类检出率仅为 2.01%；而在针对 Bot 的测试集（286,191 条）中，仅 96 条被检出，超过 99.96% 的攻击被判定为 benign 放行。这说明当前的 OOD 能力仅能提供有限的未知异常输出路径，尚无法宣称对未知攻击具备稳定的高召回能力。

## 8.4 误报漏报与决策路径分析
为解释前述测试中暴露的误报与泛化不足问题，本节结合系统的决策路径（Engine1 监督判定与 Engine2 异常检测）进行专项归因分析。

```mermaid
flowchart TD
    A["FlowRecord 输入"] --> B["Engine1 监督模型"]
    B -->|高置信攻击| C["known_attack / block"]
    B -->|低分 routed| D["Engine2 无监督检测"]
    D -->|score >= threshold| E["unknown_suspect / unknown_anomaly / alert"]
    D -->|score < threshold| F["benign / normal / pass"]

    C --> G["支持家族高召回；少量 Engine1 误封"]
    E --> H["少量 OOD 成功；benign 误报主路径"]
    F --> I["正常放行；OOD 漏报主路径"]
```

在主评估集的 11,929 条误报中，高达 11,862 条（占比 99.44%）源自 Engine2 -> unknown_suspect 路径，而由 Engine1 直接输出的高置信误封仅有 67 条。这表明 Engine1 监督模型在识别已知攻击时具有较高的纯度，系统引入的绝大部分误报代价来源于无监督补充分支对边界特征的敏感性。

与此同时，OOD 测试集中的大规模漏报主体同样集中在 Engine2 的判别环节。大量未见过的攻击样本在经过 Engine1 routed 后，其特征分布未能超过 Engine2 设定的异常阈值，最终被 normal + benign + pass 路径错误放行。

此外，当前配置下第一引擎的告警低阈值与阻断高阈值重合，导致原设计的 suspect_attack 三级缓冲分支在实测中命中率为 0。综上可知，双引擎架构成功在不破坏已知攻击主识别链路的前提下引入了异常发现出口，但现阶段的无监督阈值与特征区分度仍需深度调优，才能有效平衡未知攻击检出与误报控制的矛盾。

## 8.5 资源占用与实时性分析
轻量级部署与实时感知是 GuardFlow 的核心工程目标。本节对系统在真实运行条件下的资源消耗与响应时延进行测试。

### 8.5.1 资源占用分析

测试采集了系统在空闲、正常流量、异常/告警及持续运行（10 分钟）四类场景下的进程级 CPU 与内存（RSS）数据。由于前端目前处于 vite dev 开发模式，其实际占用高于生产环境构建版本。

| 场景 | Go 后端 | Python 推理服务 | 聚合 RSS |
| :--- | :--- | :--- | :--- |
| 空闲场景 | 39.94 / 39.94 MiB | 129.08 / 129.08 MiB | 272.76 / 272.77 MiB |
| 正常流量 | 34.16 / 39.73 MiB | 366.43 / 366.91 MiB | 543.38 / 556.22 MiB |
| 异常/告警 | 48.78 / 48.78 MiB | 309.85 / 310.44 MiB | 532.06 / 540.97 MiB |
| 持续运行 | 54.61 / 54.61 MiB | 334.61 / 374.89 MiB | 546.06 / 621.77 MiB |

### 8.5.2 实时性评估

本测试通过测量从网络事件触发到前端统计看板出现显著增量的时间，评估系统的“代理时延”。
实测数据显示，在正常流量主导场景下，统计变化被前端 SSE 观察到的代理时延约为 12.29 秒至 12.47 秒；在异常事件高发窗口，首个异常增量事件的观察时延缩短至 5.97 秒左右。

```mermaid
flowchart LR
A["抓包 / pcap"] --> B["协议解析与五元组聚合"]
B --> C["Kafka parsed flows 传输"]
C --> D["Python 推理"]
D --> E["Kafka infer results 传输"]
E --> F["Go summary 更新"]
F --> G["SSE 推送与前端展示"]

B -. 当前代理时延主要受统计窗口形成时间影响 .-> F
```

由于系统采用流级聚合机制，当前捕获的时延主要包含了流会话生命周期等待（如 5 秒空闲超时刷新）及内部统计窗口形成的时间。现有内部时间戳尚未对 Python 推理纯耗时和 SSE 传输开销进行微秒级剥离，但已证实推流和渲染并未成为十秒级响应的瓶颈。当前表现足以支撑秒级至十秒级的态势感知展示。

# 第九章 总结与展望

## 9.1 全文工作总结

本文针对资源受限环境下的网络安全防护需求，设计并实现了一套基于 Go 语言的轻量级智能网络流量异常检测系统（GuardFlow）。系统完成了从底层流量捕获到顶层态势感知的完整闭环。在关键模块实现上，构建了基于 Go 的采集控制平面，通过监听该网卡可见的网络报文，提取基于五元组的双向规范化 Flow Key，高效完成了流级特征的维度转换；同时搭建了基于 Python 的智能推理平面，利用 XGBoost 与孤立森林构建双引擎架构，并通过 Kafka 消息总线实现了高频采集与复杂推理的异步解耦。实验结果表明，系统在主评估集上对已知强特征攻击的二分类召回率达到了100%，F1-Score 约为 0.987，同时将良性流量误报率控制在 2.67% 左右，成功验证了该异构架构在普通主机环境下的可行性与有效性。

## 9.2 研究成果总结

本课题的研究成果主要体现在架构工程、模型选型与系统联调三个方面。首先，在系统架构层面，成功落地了 Go 语言在轻量级安全工具中的工程优势。通过底层的并发调度，采集循环能够在微秒级检查采集控制器的暂停状态，在不依赖重型框架的前提下，实现了高吞吐流量采集与严格的状态机流转。其次，在异常检测模型层面，规避了参数庞大的深度神经网络，论证了利用 XGBoost 等轻量级树模型结合 61 维运行期特征，同样能够精确完成高维流量数据的非线性分类。通过特征工程流水线的严格校验，有效降低了线上线下不一致的风险。最后，在系统联调与展示层面，实现了模型安全加载（Preflight）与死信队列隔离，并基于单向 SSE 机制搭建了低延迟的前端态势看板，提供了一套具备实战落地价值的部署方案。

