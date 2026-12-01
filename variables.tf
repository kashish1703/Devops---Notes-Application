variable "project_name" {
  description = "Name of the DevOps Notes application project"
  type        = string
  default     = "cloudnotes"
}

variable "environment" {
  description = "Deployment environment (dev, staging, prod)"
  type        = string
  default     = "prod"
}

variable "owner" {
  description = "Owner identifier for resource tagging"
  type        = string
  default     = "Kashish-2301730294"
}

variable "aws_region" {
  description = "AWS region for infrastructure provisioning"
  type        = string
  default     = "ap-south-1"
}

variable "vpc_cidr" {
  description = "CIDR block for the VPC"
  type        = string
  default     = "10.20.0.0/16"
}

variable "public_subnet_cidr" {
  description = "CIDR block for the public subnet"
  type        = string
  default     = "10.20.1.0/24"
}

variable "availability_zone" {
  description = "Availability zone for subnet placement"
  type        = string
  default     = "ap-south-1a"
}

variable "allowed_ssh_cidr" {
  description = "CIDR block permitted for SSH administration"
  type        = string
  default     = "0.0.0.0/0"
}

variable "ami_id" {
  description = "Ubuntu 22.04 LTS AMI ID"
  type        = string
  default     = "ami-0f58b397bc5c1f2e8"
}

variable "instance_type" {
  description = "EC2 instance type for Kubernetes cluster nodes"
  type        = string
  default     = "t3.medium"
}

variable "key_name" {
  description = "SSH key pair name registered in AWS"
  type        = string
  default     = "cloudnotes-key"
}

variable "worker_count" {
  description = "Number of Kubernetes worker nodes"
  type        = number
  default     = 2
}
