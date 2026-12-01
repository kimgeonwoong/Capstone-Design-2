# 한 프레임의 탐지 결과. header.stamp = 사진을 찍은 시각 (좌표 변환 시 TF 조회에 사용)
std_msgs/Header header
sensor_msgs/Image image
dbist_msgs/TrashBox[] boxes
