"""
    .. module:: runpodpod
        :platform: Darwin, Linux, Unix, Windows
        :synopsis: Module that contains the :class:`RunpodPod` model
                   describing a RunPod pod (container) and its runtime state
                   as reported by the RunPod REST v2 ``Pod`` schema.

    .. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2026, Code Craft AI LLC"
__credits__ = []


from typing import Any, Dict, List, Optional
from urllib.parse import urlsplit


# REST v2 ``PodStatus`` values (the ACTUAL state of the pod, unlike the v1
# ``desiredStatus`` which was the requested state).
RUNPOD_STATUS_PROVISIONING = "PROVISIONING"
RUNPOD_STATUS_STARTING = "STARTING"
RUNPOD_STATUS_RUNNING = "RUNNING"
RUNPOD_STATUS_EXITED = "EXITED"
RUNPOD_STATUS_ERROR = "ERROR"
RUNPOD_STATUS_TERMINATED = "TERMINATED"

# REST v2 status values that mean the pod can no longer reach RUNNING.
# ``EXITED`` is a stopped pod (it can be started again), so it is not listed.
RUNPOD_FAILED_STATUSES = (RUNPOD_STATUS_ERROR, RUNPOD_STATUS_TERMINATED)

# REST v2 status value that indicates a running, healthy container.
RUNPOD_RUNNING_STATUS = RUNPOD_STATUS_RUNNING


class RunpodPort:
    """
        A single live port mapping of a running RunPod pod (REST v2
        ``PodRuntimePort``).
    """

    def __init__(self, *, private_port: int, public_port: Optional[int],
                 ip: Optional[str] = None,
                 protocol: str = "tcp") -> None:
        """
            Initialize a :class:`RunpodPort`.

            :param private_port: The in-container port.
            :param public_port: The publicly-reachable port, or ``None`` when
                the port is not published.
            :param ip: The public IP the port is reachable on.
            :param protocol: The transport protocol (``tcp`` / ``http``).

            :returns: ``None``.
        """
        self.private_port = private_port
        self.public_port = public_port
        self.ip = ip
        self.protocol = protocol
        return

    def to_dict(self) -> Dict[str, Any]:
        """
            Serialize this :class:`RunpodPort` to a REST v2
            ``PodRuntimePort`` payload.

            The emitted keys match the primary key names that
            :meth:`from_dict` reads, so ``from_dict(to_dict(x))``
            reconstructs an equal record.

            :returns: A dictionary payload describing this port mapping.
        """
        rtnval: Dict[str, Any] = {
            "private": self.private_port,
            "public": self.public_port,
            "type": self.protocol,
            "ip": self.ip,
        }
        return rtnval

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RunpodPort":
        """
            Build a :class:`RunpodPort` from a REST v2 ``PodRuntimePort``
            payload.

            :param data: The raw port dictionary.

            :returns: A populated :class:`RunpodPort`.
        """
        private_port = data.get("private")
        if private_port is None:
            private_port = data.get("private_port", 0)

        public_port = data.get("public")
        if public_port is None:
            public_port = data.get("public_port")

        ip = data.get("ip")
        protocol = data.get("type")
        if protocol is None:
            protocol = data.get("protocol", "tcp")

        rtnval = cls(private_port=private_port, public_port=public_port,
                     ip=ip, protocol=protocol)
        return rtnval


class RunpodPod:
    """
        A RunPod pod (container) and its runtime state.

        Carries the provider pod identifier, the pod name, the actual pod
        status (REST v2 ``status``), the GPU type and count, the container
        image, the data center, the live public-port mappings, and the SSH
        endpoint.
    """

    def __init__(self, *, pod_id: str, name: str,
                 status: Optional[str] = None,
                 gpu_type_id: str = "", gpu_count: int = 0,
                 image_name: str = "",
                 public_ip: Optional[str] = None,
                 ports: Optional[List[RunpodPort]] = None,
                 ssh_endpoint: Optional[str] = None,
                 data_center_id: Optional[str] = None,
                 desired_status: Optional[str] = None) -> None:
        """
            Initialize a :class:`RunpodPod`.

            :param pod_id: The RunPod pod identifier.
            :param name: The pod name.
            :param status: The actual pod status (REST v2 ``PodStatus``).
            :param gpu_type_id: The GPU type the pod runs on.
            :param gpu_count: The number of GPUs attached to the pod.
            :param image_name: The container image reference.
            :param public_ip: The public IP the pod is reachable on.
            :param ports: The live public-port mappings.
            :param ssh_endpoint: An optional SSH endpoint in the form
                ``ssh://<user>@<host>:<port>``.
            :param data_center_id: The data center the pod runs in.
            :param desired_status: Deprecated alias of ``status`` kept for
                callers written against REST v1; used only when ``status``
                is not given.

            :returns: ``None``.
        """
        if status is None:
            status = desired_status
        if status is None:
            status = RUNPOD_STATUS_PROVISIONING

        self.pod_id = pod_id
        self.name = name
        self.status = status
        self.gpu_type_id = gpu_type_id
        self.gpu_count = gpu_count
        self.image_name = image_name
        self.public_ip = public_ip
        self.ports: List[RunpodPort] = []
        if ports is not None:
            self.ports = list(ports)
        self.ssh_endpoint = ssh_endpoint
        self.data_center_id = data_center_id
        return

    @property
    def desired_status(self) -> str:
        """
            Deprecated: REST v2 reports the actual state as :attr:`status`;
            this alias returns it for callers written against REST v1.

            :returns: The pod status.
        """
        rtnval = self.status
        return rtnval

    @property
    def is_running(self) -> bool:
        """
            Whether the pod's container is running and healthy.

            :returns: ``True`` when the actual status is ``RUNNING``.
        """
        rtnval = self.status == RUNPOD_RUNNING_STATUS
        return rtnval

    @property
    def is_failed(self) -> bool:
        """
            Whether the pod can no longer reach the running state.

            :returns: ``True`` when the status is ``ERROR`` or
                ``TERMINATED``.
        """
        rtnval = self.status in RUNPOD_FAILED_STATUSES
        return rtnval

    def to_dict(self) -> Dict[str, Any]:
        """
            Serialize this :class:`RunpodPod` to a REST v2 ``Pod``-shaped
            payload.

            The emitted keys match the primary key names that
            :meth:`from_dict` reads, so ``from_dict(to_dict(x))``
            reconstructs an equal record.  Port mappings are serialized
            under ``runtime.ports`` via :meth:`RunpodPort.to_dict`.

            :returns: A dictionary payload describing this pod.
        """
        port_payloads: List[Dict[str, Any]] = []
        for port in self.ports:
            port_payloads.append(port.to_dict())

        ssh_payload: Dict[str, Any] = {"proxy": None, "direct": None}
        if self.ssh_endpoint is not None:
            parts = urlsplit(self.ssh_endpoint)
            direct = {
                "host": parts.hostname,
                "port": parts.port,
                "username": parts.username,
                "command": "ssh {}@{} -p {}".format(parts.username,
                                                    parts.hostname,
                                                    parts.port),
            }
            ssh_payload["direct"] = direct

        rtnval: Dict[str, Any] = {
            "id": self.pod_id,
            "name": self.name,
            "status": self.status,
            "gpu": {"id": self.gpu_type_id, "count": self.gpu_count},
            "image": self.image_name,
            "dataCenterId": self.data_center_id,
            "ssh": ssh_payload,
            "runtime": {"ports": port_payloads},
        }
        return rtnval

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RunpodPod":
        """
            Build a :class:`RunpodPod` from a REST v2 ``Pod`` payload.

            ``public_ip`` is taken from the first live port mapping that
            carries an IP, falling back to the direct SSH host.  The SSH
            endpoint prefers the direct connection over the RunPod proxy.

            :param data: The raw pod dictionary.

            :returns: A populated :class:`RunpodPod`.
        """
        pod_id = data.get("id")
        if pod_id is None:
            pod_id = data.get("pod_id", "")

        name = data.get("name", "")

        status = data.get("status")
        if status is None:
            status = RUNPOD_STATUS_PROVISIONING

        gpu_type_id = ""
        gpu_count = 0
        gpu = data.get("gpu")
        if isinstance(gpu, dict):
            gpu_type_id = gpu.get("id", "")
            gpu_count = gpu.get("count", 0)

        image_name = data.get("image")
        if image_name is None:
            image_name = ""

        ports: List[RunpodPort] = []
        public_ip: Optional[str] = None
        runtime = data.get("runtime")
        if isinstance(runtime, dict):
            raw_ports = runtime.get("ports")
            if raw_ports is None:
                raw_ports = []
            for entry in raw_ports:
                port = RunpodPort.from_dict(entry)
                if public_ip is None and port.ip is not None:
                    public_ip = port.ip
                if port.public_port is not None:
                    ports.append(port)

        ssh_endpoint: Optional[str] = None
        ssh = data.get("ssh")
        if isinstance(ssh, dict):
            endpoint = ssh.get("direct")
            if endpoint is not None and public_ip is None:
                public_ip = endpoint.get("host")
            if endpoint is None:
                endpoint = ssh.get("proxy")
            if endpoint is not None:
                ssh_endpoint = "ssh://{}@{}:{}".format(endpoint.get("username"),
                                                       endpoint.get("host"),
                                                       endpoint.get("port"))

        data_center_id = data.get("dataCenterId")

        rtnval = cls(pod_id=pod_id, name=name, status=status,
                     gpu_type_id=gpu_type_id, gpu_count=gpu_count,
                     image_name=image_name, public_ip=public_ip,
                     ports=ports, ssh_endpoint=ssh_endpoint,
                     data_center_id=data_center_id)
        return rtnval


__all__ = ["RunpodPod", "RunpodPort", "RUNPOD_FAILED_STATUSES",
           "RUNPOD_RUNNING_STATUS", "RUNPOD_STATUS_PROVISIONING",
           "RUNPOD_STATUS_STARTING", "RUNPOD_STATUS_RUNNING",
           "RUNPOD_STATUS_EXITED", "RUNPOD_STATUS_ERROR",
           "RUNPOD_STATUS_TERMINATED"]
