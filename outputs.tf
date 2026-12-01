output "vpc_id" {
  description = "Provisioned VPC ID"
  value       = module.network.vpc_id
}

output "public_subnet_id" {
  description = "Provisioned Public Subnet ID"
  value       = module.network.public_subnet_id
}

output "security_group_id" {
  description = "Security Group ID protecting the cluster"
  value       = module.network.app_security_group_id
}

output "k8s_master_public_ip" {
  description = "Public IP address of the Kubernetes master node"
  value       = module.compute_k8s.master_public_ip
}

output "k8s_worker_public_ips" {
  description = "Public IP addresses of the Kubernetes worker nodes"
  value       = module.compute_k8s.worker_public_ips
}
