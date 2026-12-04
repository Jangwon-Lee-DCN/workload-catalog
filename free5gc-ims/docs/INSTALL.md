# Nephio·Porch 기반 Core·Edge 서비스 배포

## 1. 배포 방법

관리 클러스터의 Nephio WebUI에서 다음 순서로 진행한다.

1. 카탈로그 `catalog-ims-demo`에서 표에 적힌 패키지를 선택한다.
2. 표에 적힌 대상 Repository로 복제한다.
3. Draft의 `setters.yaml`에서 **수정 필요** 항목만 바꾼다. 나머지는 기본값을 사용한다.
4. 렌더링 → 제안 → 승인·게시한다.
5. 해당 단계의 완료 조건을 확인한 뒤 다음 패키지를 배포한다.

이미 배포한 패키지는 다시 복제하지 않고, 환경값을 변경할 때만 새 Draft로 수정·게시한다. Core·Edge 서비스는 Porch가 Git 저장소에 기록하고 각 클러스터의 ArgoCD가 적용한다.

## 2. 사용 환경과 기본값

| 항목 | 기본값 | 수정 여부 |
|---|---|---|
| 관리 namespace | `default` | 현재 관리 환경이 같으면 유지. |
| 관리 Repository | `mgmt` | 유지. |
| Core 클러스터·Repository | `core` | 유지. 검증 환경도 같은 이름 사용. |
| Edge 클러스터·Repository | `edge` | 유지. 검증 환경도 같은 이름 사용. |
| GPU 클러스터 | `demo-gpu-a` | GPU 패키지와 같은 이름 유지. |
| Core·Edge worker IP | `172.31.81.10`, `172.31.81.11` | 제공한 ENI 주소 계획을 사용하면 유지. |
| N2·N3·N4·N6 주소, NIC 이름 | 제공한 172.31 대역·`ens6`~`ens9` | 같은 주소 계획이면 유지. |
| IMS 도메인·가입자·이미지 | 패키지 기본값 | 유지. |
| DB·IMS 비밀번호, 생성 어댑터 토큰 | `password` | 제공한 데모 설정으로 유지. |
| 음성 생성 경로 | `gpu_local` | 유지. ElevenLabs 계정 입력 불필요. |

**기존 주소 계획을 그대로 쓰면 Core·Edge 서비스의 설정 대부분은 바꾸지 않는다.** 새로 생성한 AWS 리소스 ID, 관리 Gitea 주소, 공개 웹 접속값만 해당 단계에서 맞춘다.

Core 패키지 게시 전에 [MySQL용 SG 수동 설정](#mysql-접근용-aws-security-group-수동-설정)을 완료한다. 패키지는 AWS SG를 생성·변경하거나 노드 방화벽을 설치하지 않는다.

## 3. 단계별 패키지 배포

아래 패키지 경로는 이 저장소의 루트를 기준으로 한다. 실제 파일명은 `setters.yaml`이다.

| 순서 | 패키지 | 대상 Repository | `setters.yaml` 수정 필요 항목 | 그대로 사용할 항목 | 배포 여부·다음 단계 조건 |
|---|---|---|---|---|---|
| 선행 | `infra/capa-free5gc/workload-repository` | `mgmt` | 다른 카탈로그 주소·브랜치를 사용할 때만 `catalog-url`, `catalog-branch` 변경. | `catalog-name: catalog-ims-demo`, `namespace: default`. | 카탈로그가 없을 때만 배포. 이미 있으면 생략. |
| A1 | `infra/capa-free5gc/eni-controller` | `mgmt` | 기본 환경에서는 수정 없음. | 공개 controller 이미지와 설정. | Controller·CRD가 이미 있으면 생략. 없으면 배포. |
| A2 | `infra/capa-free5gc/eni-pool` | `mgmt` | `vpc-id`, `security-group-id`, `eni-retention-security-group-id`, 고정 ENI ID 8개. | 계획한 primary·secondary IP, 연결 순서, worker 이름. | 새 VPC·ENI를 쓸 때 배포·갱신. 같은 pool이 이미 준비됐다면 생략. |
| A3 | `infra/capa-free5gc/aws-clusters` | `mgmt` | A2와 같은 VPC·SG·ENI ID. `public-subnet-id`, `private-subnet-id`, `management-git-host`, `management-git-port`. 키 페어가 다르면 `ssh-key-name`. | `core-cluster-name: core`, `edge-cluster-name: edge`, 서울 AZ·AMI·VM 사양·노드 IP. | Core·Edge 클러스터를 만들 때 배포. 두 클러스터의 Node Ready와 Repository `core`·`edge` 준비 확인. |
| A4 | `free5gc-ims/core` | `core` | **수정 없음.** 주소 계획을 변경한 경우에만 해당 IP·node-name 변경. | Core·IMS·가입자·비밀번호·이미지·`inspection-enabled: 'false'`. | A3 이후 배포. Core Application `Synced/Healthy`, 가입자 Job `Complete` 확인. |
| A5 | `infra/capa-free5gc/cluster-bindings` | `mgmt` | **수정 없음.** | `core-cluster-name: core`, `edge-cluster-name: edge`. | A4 이후 배포. Core 관측 정보를 Edge로 자동 전달. 연결 Deployment Ready 확인. |
| A6 | `free5gc-ims/edge` | `edge` | `phone-hostname`, `public-subnet-id`, `public-eip-allocation-id`. 접근 대역을 바꿀 때만 `public-source-cidrs`. | UE·UPF·gNB·IMS 주소, `generation-provider: gpu_local`, `inspection-enabled: 'true'`, 토큰·이미지. | A5 이후 배포. GPU 연결 전에는 관련 Pod가 대기할 수 있음. B4 완료 후 자동 기동. |

A3에서 CNI·Multus·ArgoCD·클러스터별 저장소가 함께 준비된다. 설치자가 이를 별도로 설치하지 않는다. Core·Edge의 Secret도 서비스 패키지에 포함된다.

### A6에서 바꿀 값

`free5gc-ims/edge/setters.yaml`의 `data`에서 아래 항목만 실제 리소스로 바꾼다. 예시의 AWS ID는 설치 환경의 ID로 대체한다.

```yaml
  phone-hostname: voice.3.35.1.158.sslip.io
  public-subnet-id: subnet-0123456789abcdef0
  public-eip-allocation-id: eipalloc-0123456789abcdef0
```

| 항목 | 넣을 값 |
|---|---|
| `phone-hostname` | `voice.<웹 접속용 EIP 주소>.sslip.io`. |
| `public-subnet-id` | Core·Edge VPC에 준비한 공개 subnet ID. |
| `public-eip-allocation-id` | 같은 웹 접속용 EIP의 Allocation ID. |
| `public-source-cidrs` | 기본값 `0.0.0.0/0`은 전체 IPv4 접속 허용. 특정 대역으로 제한할 때만 변경. |

HTTPS 인증서와 NLB는 Edge 패키지에서 생성한다. 인증서 파일을 따로 만들거나 입력하지 않는다.

## 4. GPU 경로와 합류

[GPU 클러스터·서비스 배포](../gpu/README.md)는 A1~A6와 병렬로 진행한다.

| 순서 | 패키지·추가 작업 | 대상 | 수정 필요 항목 | 배포 시점 |
|---|---|---|---|---|
| B1 | `infra/capa-free5gc/gpu-cluster` | `mgmt` | VPC·공개 subnet ID. 다른 키 페어를 쓰면 SSH 키 이름. | Core·Edge 구축과 병렬로 배포. |
| B2 | `gpu-services/inject-aisrc.sh` | 관리 호스트에서 실행. | archive·SSH 키의 파일 경로. | GPU Node Ready 이후 1회 실행. |
| B3 | `infra/capa-free5gc/gpu-services` | `mgmt` | 기본 환경이면 수정 없음. | B2 전송 완료 후 배포. 하위 GPU 패키지는 자동 전달. |
| B4 | `infra/capa-free5gc/gpu-bindings` | `mgmt` | 기본 환경이면 수정 없음. | B3 게시 후 배포. GPU API·Edge API 준비를 자동 대기. |

A6는 B4 완료를 기다리지 않고 게시한다. B4가 GPU 공개 API 주소·토큰을 Edge에 전달하면 대기 중인 전화·검사 서비스가 기동한다. GPU 주소·토큰을 Core·Edge의 `setters.yaml`에 직접 입력하지 않는다.

## 5. 완료 확인

### MySQL 접근용 AWS Security Group 수동 설정

MySQL은 Core worker의 기본 ENI 사설 IP(`core-worker-ip`, 기본 `172.31.81.10`)에서 TCP 3306을 수신한다. 같은 ENI에 공인 IP가 연결되어 있으면 사설 IP에 바인딩했더라도 SG가 허용하는 경우 공인 IP를 통해 접속할 수 있다. 기본 비밀번호를 유지하는 설치에서는 MySQL 포트를 인터넷에 공개하지 않는다. Core 패키지를 게시하기 전에 아래 설정을 완료한다.

| 항목 | 설정값 |
|---|---|
| 적용 대상 | Core worker의 `core-worker-ip`를 가진 ENI에 연결된 모든 Security Group. |
| MySQL 허용 규칙 | 인바운드 `TCP / 3306 / 172.31.0.0/16`. 다른 주소 계획이면 실제 설치 VPC의 IPv4 CIDR로 변경. |
| MySQL X Protocol | 패키지가 비활성화하므로 TCP 33060 인바운드 규칙은 추가하지 않음. |
| 외부 공개 규칙 | 3306·33060을 포함하는 `0.0.0.0/0` 및 `::/0` 규칙 제거·축소. 전체 TCP·전체 트래픽 허용 규칙도 포함. |
| 다른 데모 기능 | SSH·HTTPS·SIP·RTP·Kubernetes 통신에 필요한 포트와 허용 대역은 별도 규칙으로 유지. |

AWS 콘솔에서 다음 순서로 직접 설정한다.

1. **EC2 → 인스턴스 → Core worker → 네트워킹 → 네트워크 인터페이스**에서 사설 IP `172.31.81.10`을 가진 ENI를 선택한다.
2. 해당 ENI의 **보안 그룹**을 모두 확인한다. 보안 그룹이 여러 개면 각 그룹의 허용 규칙이 합산된다. 제한용 SG를 하나 추가하는 것만으로 기존 공개 규칙이 차단되지는 않는다.
3. **보안 그룹 → 인바운드 규칙 편집 → 규칙 추가**에서 아래 값을 입력한다.

   | 콘솔 입력란 | 입력값 |
   |---|---|
   | 유형 | MySQL/Aurora 또는 사용자 지정 TCP. |
   | 프로토콜 | TCP. |
   | 포트 범위 | `3306`. |
   | 소스 유형 | 사용자 지정. |
   | 소스 | `172.31.0.0/16`. |

4. 연결된 모든 SG에서 DB 포트를 포함하는 인터넷 전체 허용 규칙을 제거한다. 기존 전체 트래픽 공개 규칙이 있다면 필요한 서비스 포트별 규칙으로 나눈다. 다른 ENI·인스턴스에서도 공유하는 SG이면 그 대상에 필요한 포트도 유지한다.
5. 저장 후 VPC 내부의 Edge P-CSCF → Core MySQL 접속은 허용되고, VPC 외부에서 Core 공인 IP의 3306 접속은 허용되지 않는지 확인한다. 33060도 외부에 열려 있지 않아야 한다.

VPC CIDR 허용은 해당 대역 전체에 DB 접속을 허용하는 방식이다. 이 설치에서는 주소별 규칙 관리 대신 해당 범위를 사용한다. 위 작업은 AWS에서 수동 수행하며 KPT·CAPA 자동화에는 포함하지 않는다.

### DB 보호·초기화 순서

| 순서 | 패키지 리소스 | 동작 |
|---|---|---|
| 1 | AWS Security Group 수동 설정 | 설치자가 Core MySQL ENI의 TCP 3306을 VPC CIDR에만 허용하고 DB 외부 공개 규칙을 제거. |
| 2 | `ims-mysql` | 노드의 `/var/lib/ims-lab/mysql` 데이터를 사용. MySQL X Protocol 비활성화. |
| 3 | `ims-db-bootstrap` Job, sync wave 1 | 같은 노드의 Unix socket으로 DB·서비스 계정 생성. 원격 `root@%` 제거. |
| 4 | HSS·I/S-CSCF, sync wave 2 | 서비스별 계정으로 DB 접속 후 테이블과 서비스를 초기화. Edge P-CSCF도 자기 DB 계정으로 접속할 때까지 대기. |
| 5 | `ims-provision-hss`, sync wave 5 | HSS API를 통해 1001·1002·1003 가입자 등록. 기존 가입자는 재사용. |

`mysql-password`, `kamailio-password`, `hss-password` 기본값은 `password`로 유지한다. MySQL Pod에는 방화벽 initContainer·sidecar가 없으며, 패키지가 노드 iptables 규칙을 변경하지 않는다.

```bash
kubectl --kubeconfig core.kubeconfig -n ims-lab wait --for=condition=complete job/ims-db-bootstrap --timeout=600s
kubectl --kubeconfig core.kubeconfig -n ims-lab logs job/ims-db-bootstrap
# IMS databases and service accounts ready
kubectl --kubeconfig core.kubeconfig -n ims-lab wait --for=condition=complete job/ims-provision-hss --timeout=600s
```

기존 설치를 갱신할 때 MySQL·HSS·I/S-CSCF·P-CSCF는 단독 Pod이므로 변경된 volume·환경 변수는 실행 중 Pod에 덮어쓸 수 없다. 통화를 종료한 후 Git 원본을 갱신하고, ArgoCD에서 해당 Pod를 삭제·재생성한다. `ims-mysql`의 hostPath 데이터 디렉터리는 삭제하지 않는다. 서비스 비밀번호가 기존 DB와 같아야 한다. 완료된 초기화 Job은 일반 Sync로 재실행되지 않는다. DB 복구가 필요하면 완료된 DB 초기화·가입자 Job을 순서대로 다시 실행한다.

### UE → N6 → GPU 공개 API 경로

| 대상 | 필요한 설정 |
|---|---|
| 공개 서브넷 | Public NAT Gateway와 EIP 배치. 라우팅 테이블의 `0.0.0.0/0`은 Internet Gateway. |
| N6 서브넷 | N6용 라우팅 테이블에 연결. `0.0.0.0/0`은 위 공개 서브넷의 NAT Gateway. |
| NAT 경로 | 라우트 상태 `active`. 삭제된 NAT를 가리키는 `blackhole` 경로 교체. |

NAT Gateway를 N6 서브넷 안에 만들고 그 서브넷의 기본 경로를 자기 NAT로 지정하지 않는다. 공개 서브넷과 N6 서브넷의 라우팅 테이블은 구분한다. NAT·라우팅 테이블은 AWS 선행 리소스이며 Core·Edge KPT 패키지가 생성하지 않는다.

UE → N6 경로 확인은 Edge 클러스터에서 실행한다. GPU 주소는 연결 패키지가 주입한 파일에서 읽으며 별도 입력하지 않는다.

```bash
kubectl --kubeconfig edge.kubeconfig -n ims-lab exec ims-ue-1 -c generation-adapter -- python3 -c '
import http.client, pathlib, urllib.parse
u = urllib.parse.urlsplit(pathlib.Path("/gpu-credentials/gpu-api").read_text().strip())
ip = "10.1.0.1"
c = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=7, source_address=(ip, 0))
c.request("GET", "/healthz")
r = c.getresponse()
print(r.status, r.read().decode())'
# 200 {"ok":true,"role":"gpu"}
```

위 명령의 source address는 UE 1의 기본 터널 IP `10.1.0.1`이다. UE 주소 계획을 변경했다면 해당 Pod의 `uesimtun0` 주소를 사용한다. Edge 노드나 MEC에서 성공한 연결만으로 UE의 N6 경로를 확인한 것으로 보지 않는다.

| 위치 | 확인할 상태 |
|---|---|
| 관리 클러스터 | Core·Edge·GPU Cluster 준비, 연결 Deployment Ready. |
| Core | ArgoCD Application `core`: `Synced/Healthy`, 가입자 Job `Complete`. |
| Edge | ArgoCD Application `edge`: `Synced/Healthy`, 공개 Certificate Ready. |
| 웹 | `https://<phone-hostname>/ims/1001/`, `/ims/1002/`: 양방향 통화·음성 생성·판별. |
| 관측 | `https://<phone-hostname>/ims/observe/`: 실제 판별 Pod `0→1→2→0`. |

명령으로 상태를 확인할 때는 준비된 kubeconfig를 사용한다.

```bash
# 관리 클러스터
kubectl -n default get clusters
kubectl -n default get repositories.config.porch.kpt.dev core edge
kubectl -n default get deployment ims-cluster-bindings ims-gpu-bindings

# Core·Edge
kubectl --kubeconfig core.kubeconfig -n argocd get application core
kubectl --kubeconfig core.kubeconfig -n ims-lab get jobs
kubectl --kubeconfig edge.kubeconfig -n argocd get application edge
kubectl --kubeconfig edge.kubeconfig -n ims-lab get certificate,ingress
```

전체 배포 순서·병렬 관계는 [배포 다이어그램](../../infra/capa-free5gc/docs/INSTALL.md#1-패키지-배포-순서), 개별 설정 키는 [설정 표](PARAMETERS.md)에 있다.
