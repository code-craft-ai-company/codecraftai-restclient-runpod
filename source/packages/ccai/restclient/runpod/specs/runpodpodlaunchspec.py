"""
    .. module:: runpodpodlaunchspec
        :platform: Darwin, Linux, Unix, Windows
        :synopsis: Module that contains the :class:`RunpodPodLaunchSpec`
                   describing a pod launch request (REST v2
                   ``CreatePodRequest``).

    .. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2026, Code Craft AI LLC"
__credits__ = []


import os

from typing import Any, Dict, List, Optional, Union

from ccai.errors.exceptions import SemanticError

from ccai.restclient.runpod.enums.runpodcloudtype import RunpodCloudType


# REST v1 exposed these ports when a create request named none; REST v2 has no
# default. The spec keeps the v1 set when ``ports`` is omitted (``None``) so
# pods stay reachable over SSH; pass ``ports=[]`` to expose nothing.
RUNPOD_V1_DEFAULT_PORTS = ("8888/http", "22/tcp")

# Mount path used for a single network volume given without an explicit path.
# REST v2 requires a path; ``/workspace`` is where the v1 pod volume lived
# (migration guide, "Pod storage").
RUNPOD_DEFAULT_VOLUME_MOUNT_PATH = "/workspace"


class RunpodPodLaunchSpec:
    """
        A pod launch request.

        Carries the GPU type and count, the pod template, the pod name, the
        container image, the container disk size, the network-volume mounts,
        the exposed ports, the environment-variable map, the capacity-tier
        cloud type, the preferred data centers, whether SSH access is
        provisioned, and an optional container start command override.
    """

    def __init__(self, *, name: str, gpu_type_id: str, gpu_count: int = 1,
                 template_id: Optional[str] = None,
                 image_name: Optional[str] = None,
                 container_disk_gb: int = 10,
                 volume_mounts: Optional[List[str]] = None,
                 ports: Optional[List[str]] = None,
                 env: Optional[Dict[str, str]] = None,
                 cloud_type: Union[RunpodCloudType, str] = RunpodCloudType.SECURE,
                 container_start_command: Optional[str] = None,
                 volume_mount_paths: Optional[Dict[str, str]] = None,
                 data_center_ids: Optional[List[str]] = None,
                 start_ssh: bool = True) -> None:
        """
            Initialize a :class:`RunpodPodLaunchSpec`.

            :param name: The pod name.
            :param gpu_type_id: The RunPod GPU type identifier.
            :param gpu_count: The number of GPUs to attach.
            :param template_id: The pod template identifier (REST v2 copies
                the template into the pod at create time).
            :param image_name: The container image; required unless
                ``template_id`` is given.
            :param container_disk_gb: Container disk size in GiB.
            :param volume_mounts: Network-volume identifiers to attach.
            :param ports: Port mapping strings (e.g. ``"8888/http"``).
                ``None`` keeps the REST v1 default
                (:data:`RUNPOD_V1_DEFAULT_PORTS`); ``[]`` exposes no ports.
            :param env: Environment-variable map.
            :param cloud_type: The capacity-tier cloud type.
            :param container_start_command: Optional container command,
                sent as the REST v2 ``args`` raw string.
            :param volume_mount_paths: Mount path per network-volume id.
                A single volume without an entry mounts at
                :data:`RUNPOD_DEFAULT_VOLUME_MOUNT_PATH`; with several
                volumes every one needs an entry.
            :param data_center_ids: Preferred data centers for placement;
                network volumes must live in the pod's data center.
            :param start_ssh: Provision SSH access (REST v2 ``startSsh``,
                which injects the account's registered SSH public keys).

            :returns: ``None``.

            :raises: :class:`SemanticError` when ``cloud_type`` is not a
                recognized value, when neither ``image_name`` nor
                ``template_id`` is given, or when a network volume has no
                mount path.
        """
        if isinstance(cloud_type, RunpodCloudType):
            cloud_type_value = cloud_type
        elif isinstance(cloud_type, str):
            try:
                cloud_type_value = RunpodCloudType(cloud_type)
            except ValueError:
                err_msg = ("RunpodPodLaunchSpec.cloud_type must be SECURE or "
                           "COMMUNITY, got {!r}.".format(cloud_type))
                raise SemanticError(err_msg) from None
        else:
            err_msg = ("RunpodPodLaunchSpec.cloud_type must be a "
                       "RunpodCloudType or string.")
            raise SemanticError(err_msg)

        if image_name is None and template_id is None:
            err_msg = ("RunpodPodLaunchSpec requires 'image_name' unless "
                       "'template_id' is given.")
            raise SemanticError(err_msg)

        self.name = name
        self.gpu_type_id = gpu_type_id
        self.gpu_count = gpu_count
        self.template_id = template_id
        self.image_name = image_name
        self.container_disk_gb = container_disk_gb
        self.volume_mounts: List[str] = []
        if volume_mounts is not None:
            self.volume_mounts = list(volume_mounts)
        self.volume_mount_paths: Dict[str, str] = {}
        if volume_mount_paths is not None:
            self.volume_mount_paths = dict(volume_mount_paths)
        self.ports: List[str] = list(RUNPOD_V1_DEFAULT_PORTS)
        if ports is not None:
            self.ports = list(ports)
        self.env: Dict[str, str] = {}
        if env is not None:
            self.env = dict(env)
        self.cloud_type = cloud_type_value
        self.container_start_command = container_start_command
        self.data_center_ids: List[str] = []
        if data_center_ids is not None:
            self.data_center_ids = list(data_center_ids)
        self.start_ssh = start_ssh

        # Resolve the mount paths now so a missing path fails at construction.
        self._network_mounts = self._resolve_network_mounts()
        return

    def _resolve_network_mounts(self) -> List[Dict[str, str]]:
        """
            Build the REST v2 ``mounts.network`` entries.

            :returns: A list of ``{"volumeId", "path"}`` dictionaries.

            :raises: :class:`SemanticError` when several volumes are given and
                one of them has no mount path.
        """
        mounts: List[Dict[str, str]] = []
        for volume_id in self.volume_mounts:
            path = self.volume_mount_paths.get(volume_id)
            if path is None:
                if len(self.volume_mounts) != 1:
                    err_msg_lines = ["RunpodPodLaunchSpec needs a mount path "
                                     "for every network volume when more "
                                     "than one is attached."]
                    err_msg_lines.append("VOLUME: {}".format(volume_id))
                    err_msg_lines.append("Pass volume_mount_paths={volume_id: path}.")
                    err_msg = os.linesep.join(err_msg_lines)
                    raise SemanticError(err_msg)
                path = RUNPOD_DEFAULT_VOLUME_MOUNT_PATH
            mounts.append({"volumeId": volume_id, "path": path})

        rtnval = mounts
        return rtnval

    def to_payload(self) -> Dict[str, Any]:
        """
            Render the spec into a RunPod REST v2 ``CreatePodRequest`` body.

            :returns: A request-body dictionary.
        """
        payload: Dict[str, Any] = {
            "name": self.name,
            "gpu": {"id": self.gpu_type_id, "count": self.gpu_count},
            "disk": self.container_disk_gb,
            "cloud": self.cloud_type.value,
            "startSsh": self.start_ssh,
        }
        if self.template_id is not None:
            payload["templateId"] = self.template_id
        if self.image_name is not None:
            payload["image"] = self.image_name
        if len(self._network_mounts) > 0:
            payload["mounts"] = {"network": list(self._network_mounts)}
        if len(self.ports) > 0:
            payload["ports"] = list(self.ports)
        if len(self.env) > 0:
            payload["env"] = dict(self.env)
        if self.container_start_command is not None:
            payload["args"] = self.container_start_command
        if len(self.data_center_ids) > 0:
            payload["dataCenterIds"] = list(self.data_center_ids)

        rtnval = payload
        return rtnval


__all__ = ["RunpodPodLaunchSpec", "RUNPOD_V1_DEFAULT_PORTS",
           "RUNPOD_DEFAULT_VOLUME_MOUNT_PATH"]
